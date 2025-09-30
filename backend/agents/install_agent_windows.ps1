# Server Supervision Platform - Windows Agent Installation Script
# This script installs and configures the monitoring agent on Windows systems

param(
    [string]$BackendUrl = "https://app-creator-595.preview.emergentagent.com/api",
    [string]$AgentToken = "supervision-agent-token-2024",
    [string]$ServerName = $env:COMPUTERNAME,
    [int]$CollectionInterval = 60
)

# Check if running as administrator
if (-NOT ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole] "Administrator")) {
    Write-Host "❌ This script must be run as Administrator" -ForegroundColor Red
    Write-Host "Right-click PowerShell and select 'Run as Administrator'" -ForegroundColor Yellow
    pause
    exit 1
}

Write-Host "🚀 Server Supervision Platform - Windows Agent Installation" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# Configuration
$AgentName = "SupervisionAgent"
$AgentDir = "C:\Program Files\SupervisionAgent"
$ConfigFile = "$AgentDir\config.json"
$LogFile = "$AgentDir\agent.log"
$AgentId = "$AgentName-$ServerName-$(Get-Date -Format 'yyyyMMddHHmmss')"

# Create agent directory
Write-Host "📁 Creating agent directory..." -ForegroundColor Green
if (!(Test-Path $AgentDir)) {
    New-Item -ItemType Directory -Path $AgentDir -Force | Out-Null
}

# Create configuration file
Write-Host "⚙️ Creating configuration..." -ForegroundColor Green
$Config = @{
    BackendUrl = $BackendUrl
    AgentToken = $AgentToken
    ServerName = $ServerName
    AgentId = $AgentId
    CollectionInterval = $CollectionInterval
    LogLines = 100
} | ConvertTo-Json

$Config | Out-File -FilePath $ConfigFile -Encoding UTF8

# Create the agent PowerShell script
Write-Host "📝 Creating agent script..." -ForegroundColor Green
$AgentScript = @'
# Server Supervision Agent for Windows
param([string]$ConfigPath = "C:\Program Files\SupervisionAgent\config.json")

# Import required assemblies
Add-Type -AssemblyName System.Net.Http
Add-Type -AssemblyName System.Web.Extensions

# Setup logging
function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $LogMessage = "[$Timestamp] [$Level] $Message"
    Write-Host $LogMessage
    $LogMessage | Out-File -FilePath "C:\Program Files\SupervisionAgent\agent.log" -Append -Encoding UTF8
}

class SupervisionAgent {
    [hashtable]$Config
    [System.Net.Http.HttpClient]$HttpClient
    
    SupervisionAgent([string]$ConfigPath) {
        $this.LoadConfig($ConfigPath)
        $this.HttpClient = New-Object System.Net.Http.HttpClient
        $this.HttpClient.DefaultRequestHeaders.Add("Authorization", "Bearer $($this.Config.AgentToken)")
        $this.HttpClient.DefaultRequestHeaders.Add("Content-Type", "application/json")
    }
    
    [void]LoadConfig([string]$ConfigPath) {
        try {
            $configContent = Get-Content -Path $ConfigPath -Raw | ConvertFrom-Json
            $this.Config = @{}
            $configContent.PSObject.Properties | ForEach-Object {
                $this.Config[$_.Name] = $_.Value
            }
            Write-Log "Configuration loaded successfully"
        }
        catch {
            Write-Log "Failed to load configuration: $_" "ERROR"
            throw
        }
    }
    
    [hashtable]CollectSystemMetrics() {
        try {
            Write-Log "Collecting system metrics..."
            
            # Get CPU usage
            $cpu = Get-WmiObject -Class Win32_Processor | Measure-Object -Property LoadPercentage -Average
            $cpuUsage = if ($cpu.Average) { $cpu.Average } else { 0 }
            
            # Get memory info
            $memory = Get-WmiObject -Class Win32_OperatingSystem
            $totalMemory = [math]::Round($memory.TotalVisibleMemorySize * 1024)
            $freeMemory = [math]::Round($memory.FreePhysicalMemory * 1024)
            $usedMemory = $totalMemory - $freeMemory
            $memoryPercent = [math]::Round(($usedMemory / $totalMemory) * 100, 2)
            
            # Get disk info for C: drive
            $disk = Get-WmiObject -Class Win32_LogicalDisk -Filter "DeviceID='C:'"
            $diskTotal = $disk.Size
            $diskFree = $disk.FreeSpace
            $diskUsed = $diskTotal - $diskFree
            $diskPercent = [math]::Round(($diskUsed / $diskTotal) * 100, 2)
            
            # Get network statistics
            $networkAdapters = Get-WmiObject -Class Win32_PerfRawData_Tcpip_NetworkInterface | Where-Object { $_.Name -notlike "*Loopback*" -and $_.Name -notlike "*isatap*" }
            $totalBytesSent = ($networkAdapters | Measure-Object -Property BytesSentPerSec -Sum).Sum
            $totalBytesReceived = ($networkAdapters | Measure-Object -Property BytesReceivedPerSec -Sum).Sum
            
            # Get process count
            $processCount = (Get-Process).Count
            
            # Get uptime
            $uptime = (Get-Date) - (Get-CimInstance -ClassName Win32_OperatingSystem).LastBootUpTime
            
            return @{
                cpu_percent = $cpuUsage
                memory = @{
                    total = $totalMemory
                    used = $usedMemory
                    free = $freeMemory
                    percent = $memoryPercent
                }
                disk = @{
                    total = $diskTotal
                    used = $diskUsed
                    free = $diskFree
                    percent = $diskPercent
                }
                network = @{
                    bytes_sent = $totalBytesSent
                    bytes_recv = $totalBytesReceived
                }
                processes = $processCount
                uptime = $uptime.TotalSeconds
            }
        }
        catch {
            Write-Log "Failed to collect system metrics: $_" "ERROR"
            return @{}
        }
    }
    
    [array]CollectSystemLogs() {
        try {
            Write-Log "Collecting system logs..."
            $logs = @()
            $logLimit = $this.Config.LogLines
            
            # Collect Windows Event Logs
            $eventSources = @(
                @{Name = "System"; LogName = "System"},
                @{Name = "Application"; LogName = "Application"},
                @{Name = "Security"; LogName = "Security"}
            )
            
            foreach ($source in $eventSources) {
                try {
                    $events = Get-WinEvent -LogName $source.LogName -MaxEvents $logLimit -ErrorAction SilentlyContinue
                    foreach ($event in $events) {
                        $level = switch ($event.LevelDisplayName) {
                            "Error" { "ERROR" }
                            "Warning" { "WARNING" }
                            "Information" { "INFO" }
                            default { "INFO" }
                        }
                        
                        $logs += @{
                            timestamp = $event.TimeCreated.ToString("yyyy-MM-ddTHH:mm:ss")
                            source = "EventLog-$($source.Name)"
                            level = $level
                            message = "$($event.Id): $($event.LevelDisplayName) - $($event.Message)"
                        }
                    }
                }
                catch {
                    Write-Log "Failed to read $($source.Name) event log: $_" "WARNING"
                }
            }
            
            return $logs | Select-Object -Last $logLimit
        }
        catch {
            Write-Log "Failed to collect system logs: $_" "ERROR"
            return @()
        }
    }
    
    [hashtable]GetOSInfo() {
        try {
            $os = Get-WmiObject -Class Win32_OperatingSystem
            $cs = Get-WmiObject -Class Win32_ComputerSystem
            
            return @{
                platform = "Windows"
                release = $os.Version
                version = $os.Caption
                machine = $cs.SystemType
                processor = $cs.Processor
                hostname = $env:COMPUTERNAME
                distribution = $os.Caption
                distribution_version = $os.Version
                architecture = $os.OSArchitecture
            }
        }
        catch {
            Write-Log "Failed to get OS info: $_" "ERROR"
            return @{
                platform = "Windows"
                hostname = $env:COMPUTERNAME
                error = $_.Exception.Message
            }
        }
    }
    
    [bool]SendData([hashtable]$Data) {
        try {
            $json = $Data | ConvertTo-Json -Depth 10 -Compress
            $content = New-Object System.Net.Http.StringContent($json, [System.Text.Encoding]::UTF8, "application/json")
            
            $url = "$($this.Config.BackendUrl)/agents/data"
            $response = $this.HttpClient.PostAsync($url, $content).Result
            
            if ($response.IsSuccessStatusCode) {
                Write-Log "Data sent successfully"
                return $true
            }
            else {
                $errorContent = $response.Content.ReadAsStringAsync().Result
                Write-Log "Failed to send data: $($response.StatusCode) - $errorContent" "ERROR"
                return $false
            }
        }
        catch {
            Write-Log "Network error sending data: $_" "ERROR"
            return $false
        }
    }
    
    [bool]RunCollection() {
        try {
            Write-Log "Starting data collection..."
            
            # Collect all data
            $metrics = $this.CollectSystemMetrics()
            $logs = $this.CollectSystemLogs()
            $osInfo = $this.GetOSInfo()
            
            # Prepare payload
            $data = @{
                agent_id = $this.Config.AgentId
                server_name = $this.Config.ServerName
                hostname = $env:COMPUTERNAME
                os_info = $osInfo
                metrics = $metrics
                logs = $logs
                timestamp = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss")
            }
            
            # Send data
            $success = $this.SendData($data)
            
            if ($success) {
                Write-Log "Collection completed successfully. Sent $($logs.Count) log entries."
            }
            else {
                Write-Log "Collection completed but failed to send data" "ERROR"
            }
            
            return $success
        }
        catch {
            Write-Log "Collection failed: $_" "ERROR"
            return $false
        }
    }
}

# Main execution
try {
    if (!(Test-Path $ConfigPath)) {
        Write-Log "Config file not found: $ConfigPath" "ERROR"
        exit 1
    }
    
    $agent = [SupervisionAgent]::new($ConfigPath)
    $success = $agent.RunCollection()
    
    if ($success) {
        exit 0
    }
    else {
        exit 1
    }
}
catch {
    Write-Log "Agent execution failed: $_" "ERROR"
    exit 1
}
'@

$AgentScript | Out-File -FilePath "$AgentDir\agent.ps1" -Encoding UTF8

# Create scheduled task
Write-Host "⏰ Creating scheduled task..." -ForegroundColor Green

$TaskAction = New-ScheduledTaskAction -Execute "PowerShell.exe" -Argument "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$AgentDir\agent.ps1`""
$TaskTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 1)
$TaskSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RunOnlyIfNetworkAvailable
$TaskPrincipal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest

Register-ScheduledTask -TaskName $AgentName -Action $TaskAction -Trigger $TaskTrigger -Settings $TaskSettings -Principal $TaskPrincipal -Force | Out-Null

# Test the agent
Write-Host "🧪 Testing the agent..." -ForegroundColor Green
Start-ScheduledTask -TaskName $AgentName

Start-Sleep -Seconds 5

$task = Get-ScheduledTask -TaskName $AgentName
if ($task.State -eq "Ready") {
    Write-Host "✅ Agent installed and configured successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "📊 Agent Status:" -ForegroundColor Yellow
    Write-Host "  - Task State: $($task.State)" -ForegroundColor White
    Write-Host "  - Next Run: $($task.NextRunTime)" -ForegroundColor White
    Write-Host ""
    Write-Host "📋 Useful Commands:" -ForegroundColor Yellow
    Write-Host "  - Check status: Get-ScheduledTask -TaskName '$AgentName'" -ForegroundColor White
    Write-Host "  - View logs: Get-Content '$LogFile'" -ForegroundColor White
    Write-Host "  - Stop agent: Disable-ScheduledTask -TaskName '$AgentName'" -ForegroundColor White
    Write-Host "  - Start agent: Enable-ScheduledTask -TaskName '$AgentName'" -ForegroundColor White
    Write-Host ""
    Write-Host "🔧 Configuration file: $ConfigFile" -ForegroundColor Yellow
    Write-Host "📁 Agent directory: $AgentDir" -ForegroundColor Yellow
}
else {
    Write-Host "❌ Failed to configure the agent properly" -ForegroundColor Red
    Write-Host "Task state: $($task.State)" -ForegroundColor Yellow
    Write-Host "Check the task in Task Scheduler for more details" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "🎉 Installation completed!" -ForegroundColor Green
Write-Host "The agent will collect and send data every minute to: $BackendUrl" -ForegroundColor Cyan

pause