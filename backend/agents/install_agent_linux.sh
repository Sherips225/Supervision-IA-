#!/bin/bash

# Server Supervision Platform - Linux Agent Installation Script
# This script installs and configures the monitoring agent on Linux systems

set -e

# Configuration
AGENT_NAME="supervision-agent"
AGENT_DIR="/opt/supervision-agent"
SERVICE_FILE="/etc/systemd/system/${AGENT_NAME}.service"
TIMER_FILE="/etc/systemd/system/${AGENT_NAME}.timer"
CONFIG_FILE="${AGENT_DIR}/config.conf"

# Default values (can be overridden)
BACKEND_URL="${BACKEND_URL:-https://app-creator-595.preview.emergentagent.com/api}"
AGENT_TOKEN="${AGENT_TOKEN:-supervision-agent-token-2024}"
SERVER_NAME="${HOSTNAME}"

echo "🚀 Server Supervision Platform - Linux Agent Installation"
echo "========================================================"

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   echo "❌ This script must be run as root"
   exit 1
fi

# Install dependencies
echo "📦 Installing dependencies..."
if command -v apt-get &> /dev/null; then
    apt-get update
    apt-get install -y curl jq wget python3 python3-pip
elif command -v yum &> /dev/null; then
    yum update -y
    yum install -y curl jq wget python3 python3-pip
elif command -v dnf &> /dev/null; then
    dnf update -y
    dnf install -y curl jq wget python3 python3-pip
else
    echo "❌ Unsupported package manager. Please install curl, jq, wget, python3, and python3-pip manually."
    exit 1
fi

# Create agent directory
echo "📁 Creating agent directory..."
mkdir -p ${AGENT_DIR}
cd ${AGENT_DIR}

# Create configuration file
echo "⚙️ Creating configuration..."
cat > ${CONFIG_FILE} << EOF
BACKEND_URL=${BACKEND_URL}
AGENT_TOKEN=${AGENT_TOKEN}
SERVER_NAME=${SERVER_NAME}
AGENT_ID=${AGENT_NAME}-$(hostname)-$(date +%s)
COLLECTION_INTERVAL=60
LOG_LINES=100
EOF

# Create the agent script
echo "📝 Creating agent script..."
cat > ${AGENT_DIR}/agent.py << 'EOF'
#!/usr/bin/env python3

import os
import json
import time
import subprocess
import platform
import psutil
import requests
from datetime import datetime
import logging
import sys

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/supervision-agent.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class SupervisionAgent:
    def __init__(self, config_file):
        self.load_config(config_file)
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {self.agent_token}',
            'Content-Type': 'application/json'
        })
    
    def load_config(self, config_file):
        """Load configuration from file"""
        config = {}
        try:
            with open(config_file, 'r') as f:
                for line in f:
                    if '=' in line and not line.startswith('#'):
                        key, value = line.strip().split('=', 1)
                        config[key] = value
            
            self.backend_url = config.get('BACKEND_URL', 'http://localhost:8001/api')
            self.agent_token = config.get('AGENT_TOKEN', 'supervision-agent-token-2024')
            self.server_name = config.get('SERVER_NAME', platform.node())
            self.agent_id = config.get('AGENT_ID', f'agent-{platform.node()}')
            self.collection_interval = int(config.get('COLLECTION_INTERVAL', 60))
            self.log_lines = int(config.get('LOG_LINES', 100))
            
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            sys.exit(1)
    
    def collect_system_metrics(self):
        """Collect system performance metrics"""
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            # Get load average (Linux specific)
            load_avg = os.getloadavg() if hasattr(os, 'getloadavg') else [0, 0, 0]
            
            # Get network stats
            net_io = psutil.net_io_counters()
            
            # Get process count
            process_count = len(psutil.pids())
            
            return {
                'cpu_percent': cpu_percent,
                'memory': {
                    'total': memory.total,
                    'available': memory.available,
                    'percent': memory.percent,
                    'used': memory.used,
                    'free': memory.free
                },
                'disk': {
                    'total': disk.total,
                    'used': disk.used,
                    'free': disk.free,
                    'percent': (disk.used / disk.total) * 100
                },
                'load_average': {
                    '1min': load_avg[0],
                    '5min': load_avg[1],
                    '15min': load_avg[2]
                },
                'network': {
                    'bytes_sent': net_io.bytes_sent,
                    'bytes_recv': net_io.bytes_recv,
                    'packets_sent': net_io.packets_sent,
                    'packets_recv': net_io.packets_recv
                },
                'processes': process_count,
                'uptime': time.time() - psutil.boot_time()
            }
        except Exception as e:
            logger.error(f"Failed to collect system metrics: {e}")
            return {}
    
    def collect_system_logs(self):
        """Collect recent system logs"""
        logs = []
        log_sources = [
            '/var/log/syslog',
            '/var/log/messages',
            '/var/log/kern.log',
            '/var/log/auth.log',
            '/var/log/secure'
        ]
        
        for log_file in log_sources:
            if os.path.exists(log_file):
                try:
                    # Get last N lines from log file
                    cmd = f'tail -n {self.log_lines} {log_file}'
                    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
                    
                    if result.returncode == 0:
                        for line in result.stdout.strip().split('\n'):
                            if line.strip():
                                logs.append({
                                    'timestamp': datetime.now().isoformat(),
                                    'source': log_file,
                                    'level': self.parse_log_level(line),
                                    'message': line.strip()
                                })
                except Exception as e:
                    logger.warning(f"Failed to read {log_file}: {e}")
        
        # Also collect systemd journal logs
        try:
            cmd = f'journalctl --no-pager -n {self.log_lines} --output=short-iso'
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            
            if result.returncode == 0:
                for line in result.stdout.strip().split('\n'):
                    if line.strip() and not line.startswith('--'):
                        logs.append({
                            'timestamp': datetime.now().isoformat(),
                            'source': 'journalctl',
                            'level': self.parse_log_level(line),
                            'message': line.strip()
                        })
        except Exception as e:
            logger.warning(f"Failed to read journalctl: {e}")
        
        return logs[-self.log_lines:]  # Return last N logs
    
    def parse_log_level(self, log_line):
        """Parse log level from log line"""
        log_line_lower = log_line.lower()
        if any(word in log_line_lower for word in ['error', 'err', 'failed', 'failure']):
            return 'ERROR'
        elif any(word in log_line_lower for word in ['warn', 'warning']):
            return 'WARNING'
        elif any(word in log_line_lower for word in ['info', 'information']):
            return 'INFO'
        elif any(word in log_line_lower for word in ['debug']):
            return 'DEBUG'
        else:
            return 'INFO'
    
    def get_os_info(self):
        """Get operating system information"""
        try:
            with open('/etc/os-release', 'r') as f:
                os_release = {}
                for line in f:
                    if '=' in line:
                        key, value = line.strip().split('=', 1)
                        os_release[key] = value.strip('"')
            
            return {
                'platform': platform.system(),
                'release': platform.release(),
                'version': platform.version(),
                'machine': platform.machine(),
                'processor': platform.processor(),
                'hostname': platform.node(),
                'distribution': os_release.get('NAME', 'Unknown'),
                'distribution_version': os_release.get('VERSION', 'Unknown'),
                'kernel': platform.uname().release
            }
        except Exception as e:
            logger.error(f"Failed to get OS info: {e}")
            return {
                'platform': platform.system(),
                'hostname': platform.node(),
                'error': str(e)
            }
    
    def send_data(self, data):
        """Send collected data to the backend"""
        try:
            url = f"{self.backend_url}/agents/data"
            response = self.session.post(url, json=data, timeout=30)
            
            if response.status_code == 200:
                logger.info("Data sent successfully")
                return True
            else:
                logger.error(f"Failed to send data: {response.status_code} - {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error sending data: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending data: {e}")
            return False
    
    def run_collection(self):
        """Run a single data collection cycle"""
        try:
            logger.info("Starting data collection...")
            
            # Collect all data
            metrics = self.collect_system_metrics()
            logs = self.collect_system_logs()
            os_info = self.get_os_info()
            
            # Prepare payload
            data = {
                'agent_id': self.agent_id,
                'server_name': self.server_name,
                'hostname': platform.node(),
                'os_info': os_info,
                'metrics': metrics,
                'logs': logs,
                'timestamp': datetime.now().isoformat()
            }
            
            # Send data
            success = self.send_data(data)
            
            if success:
                logger.info(f"Collection completed successfully. Sent {len(logs)} log entries.")
            else:
                logger.error("Collection completed but failed to send data")
            
            return success
            
        except Exception as e:
            logger.error(f"Collection failed: {e}")
            return False

def main():
    """Main function"""
    config_file = '/opt/supervision-agent/config.conf'
    
    if not os.path.exists(config_file):
        logger.error(f"Config file not found: {config_file}")
        sys.exit(1)
    
    agent = SupervisionAgent(config_file)
    
    # Run collection
    success = agent.run_collection()
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()
EOF

# Make agent script executable
chmod +x ${AGENT_DIR}/agent.py

# Install Python dependencies
echo "🐍 Installing Python dependencies..."
pip3 install psutil requests

# Create systemd service file
echo "🔧 Creating systemd service..."
cat > ${SERVICE_FILE} << EOF
[Unit]
Description=Server Supervision Agent
After=network.target

[Service]
Type=oneshot
User=root
ExecStart=/usr/bin/python3 ${AGENT_DIR}/agent.py
WorkingDirectory=${AGENT_DIR}
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# Create systemd timer file
echo "⏰ Creating systemd timer..."
cat > ${TIMER_FILE} << EOF
[Unit]
Description=Run Server Supervision Agent every minute
Requires=${AGENT_NAME}.service

[Timer]
OnCalendar=*:*:00
Persistent=true

[Install]
WantedBy=timers.target
EOF

# Enable and start the service
echo "🚀 Enabling and starting the agent..."
systemctl daemon-reload
systemctl enable ${AGENT_NAME}.timer
systemctl start ${AGENT_NAME}.timer

# Test the agent
echo "🧪 Testing the agent..."
systemctl start ${AGENT_NAME}.service

if systemctl is-active --quiet ${AGENT_NAME}.timer; then
    echo "✅ Agent installed and started successfully!"
    echo ""
    echo "📊 Agent Status:"
    echo "  - Service: $(systemctl is-active ${AGENT_NAME}.service)"
    echo "  - Timer: $(systemctl is-active ${AGENT_NAME}.timer)"
    echo ""
    echo "📋 Useful Commands:"
    echo "  - Check status: systemctl status ${AGENT_NAME}.timer"
    echo "  - View logs: journalctl -u ${AGENT_NAME}.service -f"
    echo "  - Stop agent: systemctl stop ${AGENT_NAME}.timer"
    echo "  - Start agent: systemctl start ${AGENT_NAME}.timer"
    echo ""
    echo "🔧 Configuration file: ${CONFIG_FILE}"
    echo "📁 Agent directory: ${AGENT_DIR}"
else
    echo "❌ Failed to start the agent"
    echo "Check logs with: journalctl -u ${AGENT_NAME}.service"
    exit 1
fi

echo ""
echo "🎉 Installation completed successfully!"
echo "The agent will now collect and send data every minute to: ${BACKEND_URL}"