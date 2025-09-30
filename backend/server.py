from fastapi import FastAPI, APIRouter, HTTPException, Depends, status, BackgroundTasks
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import json
import aiofiles
import psutil
import asyncio
from emergentintegrations.llm.chat import LlmChat, UserMessage
import io
import base64
from weasyprint import HTML, CSS
from weasyprint.text.fonts import FontConfiguration
from fastapi.responses import StreamingResponse

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI(title="Plateforme de Supervision Intelligente", description="Plateforme de Monitoring et d'Analyse de Serveurs Alimentée par l'IA")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Authentication
security = HTTPBearer()
AGENT_TOKEN = os.environ.get('AGENT_TOKEN', 'supervision-agent-token-2024')

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if credentials.credentials != AGENT_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials

# Pydantic Models
class ServerBase(BaseModel):
    name: str
    host: str
    os_type: str  # 'linux' or 'windows'
    description: Optional[str] = ""
    tags: List[str] = []

class ServerCreate(ServerBase):
    username: Optional[str] = None
    password: Optional[str] = None

class Server(ServerBase):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: str = "inactive"  # active, inactive, error
    last_seen: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AgentData(BaseModel):
    agent_id: str
    server_name: str
    hostname: str
    os_info: Dict[str, Any]
    metrics: Dict[str, Any]
    logs: List[Dict[str, Any]]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class LogAnalysisRequest(BaseModel):
    server_ids: Optional[List[str]] = []
    analysis_type: str = "security"  # security, performance, troubleshooting, general
    time_range: str = "last_hour"  # last_hour, last_24h, last_week
    custom_prompt: Optional[str] = None

class AnalysisResult(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    analysis_type: str
    server_ids: List[str]
    summary: str
    recommendations: List[str]
    severity: str  # low, medium, high, critical
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class SystemStats(BaseModel):
    total_servers: int
    active_agents: int
    critical_alerts: int
    uptime_percentage: float
    last_analysis: Optional[datetime] = None

# Local Analysis Service (Sans Internet)
class LocalAnalysisService:
    def __init__(self):
        # Règles de détection locales
        self.security_patterns = [
            {"pattern": r"failed.*password|authentication.*failed|invalid.*login", "severity": "high", "type": "auth_failure"},
            {"pattern": r"unauthorized|access.*denied|permission.*denied", "severity": "medium", "type": "access_denied"},
            {"pattern": r"attack|intrusion|malware|virus", "severity": "critical", "type": "security_threat"},
            {"pattern": r"ssh.*break.*in|brute.*force", "severity": "critical", "type": "brute_force"},
        ]
        
        self.performance_patterns = [
            {"pattern": r"out.*of.*memory|memory.*exhausted|oom.*killer", "severity": "critical", "type": "memory_issue"},
            {"pattern": r"disk.*full|no.*space.*left|filesystem.*full", "severity": "high", "type": "disk_space"},
            {"pattern": r"cpu.*high|load.*average.*high", "severity": "high", "type": "cpu_load"},
            {"pattern": r"timeout|connection.*reset|network.*unreachable", "severity": "medium", "type": "network_issue"},
        ]
        
        self.system_patterns = [
            {"pattern": r"service.*failed|daemon.*crashed|process.*died", "severity": "high", "type": "service_failure"},
            {"pattern": r"kernel.*panic|segmentation.*fault", "severity": "critical", "type": "system_crash"},
            {"pattern": r"error.*starting|failed.*to.*start", "severity": "medium", "type": "startup_failure"},
        ]
    
    async def analyze_logs(self, logs_data: List[Dict], analysis_type: str, custom_prompt: Optional[str] = None) -> Dict[str, Any]:
        """Analyser les logs avec des règles locales prédéfinies"""
        try:
            # Sélectionner les patterns selon le type d'analyse
            patterns = self._get_patterns_for_type(analysis_type)
            
            # Analyser les logs
            findings = []
            severity_counts = {"low": 0, "medium": 0, "high": 0, "critical": 0}
            issue_types = {}
            
            for log_entry in logs_data:
                message = log_entry.get('message', '').lower()
                level = log_entry.get('level', 'INFO')
                
                # Vérifier chaque pattern
                for pattern_rule in patterns:
                    import re
                    if re.search(pattern_rule["pattern"], message, re.IGNORECASE):
                        severity = pattern_rule["severity"]
                        issue_type = pattern_rule["type"]
                        
                        findings.append({
                            "message": log_entry.get('message', ''),
                            "severity": severity,
                            "type": issue_type,
                            "timestamp": log_entry.get('timestamp'),
                            "source": log_entry.get('source')
                        })
                        
                        severity_counts[severity] += 1
                        issue_types[issue_type] = issue_types.get(issue_type, 0) + 1
            
            # Déterminer la sévérité globale
            overall_severity = "low"
            if severity_counts["critical"] > 0:
                overall_severity = "critical"
            elif severity_counts["high"] > 0:
                overall_severity = "high"
            elif severity_counts["medium"] > 0:
                overall_severity = "medium"
            
            # Générer le résumé et les recommandations
            summary = self._generate_local_summary(findings, issue_types, analysis_type)
            recommendations = self._generate_local_recommendations(findings, issue_types, analysis_type)
            
            return {
                "summary": summary,
                "findings": [f["message"] for f in findings[:10]],  # Top 10
                "recommendations": recommendations,
                "severity": overall_severity,
                "immediate_actions": self._get_immediate_actions(findings),
                "details": f"Analyse locale effectuée sur {len(logs_data)} entrées de logs. {len(findings)} problèmes détectés."
            }
            
        except Exception as e:
            logging.error(f"Local Analysis failed: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Analyse locale échouée: {str(e)}")
    
    def _get_patterns_for_type(self, analysis_type: str) -> List[Dict]:
        """Récupérer les patterns selon le type d'analyse"""
        if analysis_type == "security":
            return self.security_patterns
        elif analysis_type == "performance":
            return self.performance_patterns
        elif analysis_type == "troubleshooting":
            return self.system_patterns
        else:  # general
            return self.security_patterns + self.performance_patterns + self.system_patterns
    
    def _generate_local_summary(self, findings: List[Dict], issue_types: Dict, analysis_type: str) -> str:
        """Générer un résumé basé sur les résultats locaux"""
        if not findings:
            return f"Aucun problème détecté lors de l'analyse {analysis_type}. Système stable."
        
        total_issues = len(findings)
        critical_count = len([f for f in findings if f["severity"] == "critical"])
        high_count = len([f for f in findings if f["severity"] == "high"])
        
        summary = f"Analyse {analysis_type} terminée: {total_issues} problème(s) détecté(s)."
        
        if critical_count > 0:
            summary += f" {critical_count} problème(s) critique(s) nécessitent une attention immédiate."
        if high_count > 0:
            summary += f" {high_count} problème(s) de haute priorité identifié(s)."
        
        # Ajouter les types de problèmes les plus fréquents
        top_issues = sorted(issue_types.items(), key=lambda x: x[1], reverse=True)[:3]
        if top_issues:
            issue_names = {"auth_failure": "échecs d'authentification", "memory_issue": "problèmes mémoire", 
                          "disk_space": "espace disque insuffisant", "service_failure": "défaillances de service"}
            top_names = [issue_names.get(issue[0], issue[0]) for issue in top_issues]
            summary += f" Principaux problèmes: {', '.join(top_names)}."
        
        return summary
    
    def _generate_local_recommendations(self, findings: List[Dict], issue_types: Dict, analysis_type: str) -> List[str]:
        """Générer des recommandations basées sur les problèmes détectés"""
        recommendations = []
        
        # Recommandations par type de problème
        if "auth_failure" in issue_types:
            recommendations.append("Vérifier les logs d'authentification et bloquer les IP suspectes")
            recommendations.append("Renforcer la politique de mots de passe")
        
        if "memory_issue" in issue_types:
            recommendations.append("Augmenter la mémoire RAM ou optimiser les processus gourmands")
            recommendations.append("Redémarrer les services problématiques")
        
        if "disk_space" in issue_types:
            recommendations.append("Nettoyer l'espace disque: logs anciens, fichiers temporaires")
            recommendations.append("Configurer la rotation automatique des logs")
        
        if "service_failure" in issue_types:
            recommendations.append("Redémarrer les services défaillants")
            recommendations.append("Vérifier la configuration des services")
        
        if "security_threat" in issue_types:
            recommendations.append("Scanner le système avec un antivirus mis à jour")
            recommendations.append("Vérifier l'intégrité des fichiers système")
        
        if "network_issue" in issue_types:
            recommendations.append("Vérifier la connectivité réseau et la configuration")
            recommendations.append("Redémarrer les services réseau si nécessaire")
        
        # Recommandations générales si pas de problème spécifique
        if not recommendations:
            recommendations = [
                "Maintenir les logs sous surveillance continue",
                "Appliquer les mises à jour de sécurité système",
                "Vérifier les sauvegardes régulièrement"
            ]
        
        return recommendations
    
    def _get_immediate_actions(self, findings: List[Dict]) -> List[str]:
        """Actions immédiates pour les problèmes critiques"""
        actions = []
        critical_findings = [f for f in findings if f["severity"] == "critical"]
        
        for finding in critical_findings:
            if finding["type"] == "memory_issue":
                actions.append("Redémarrer le serveur si la mémoire est critique")
            elif finding["type"] == "security_threat":
                actions.append("Isoler le serveur du réseau immédiatement")
            elif finding["type"] == "system_crash":
                actions.append("Vérifier l'intégrité du système de fichiers")
        
        return actions

    def _get_system_prompt(self, analysis_type: str) -> str:
        base_prompt = """You are an expert system administrator and cybersecurity analyst. 
        Analyze server logs and provide actionable insights and recommendations."""
        
        type_specific = {
            "security": "Focus on security threats, vulnerabilities, and suspicious activities. Identify potential breaches, failed login attempts, and unauthorized access.",
            "performance": "Focus on system performance issues, resource utilization, and optimization opportunities. Identify bottlenecks and efficiency improvements.",
            "troubleshooting": "Focus on identifying errors, failures, and system issues. Provide root cause analysis and solution recommendations.",
            "general": "Provide a comprehensive analysis covering security, performance, and system health aspects."
        }
        
        return f"{base_prompt}\n\n{type_specific.get(analysis_type, type_specific['general'])}"
    
    def _format_logs_for_analysis(self, logs_data: List[Dict]) -> str:
        """Format logs for AI analysis"""
        formatted_lines = []
        for log_entry in logs_data:
            if isinstance(log_entry, dict):
                timestamp = log_entry.get('timestamp', 'Unknown')
                level = log_entry.get('level', 'INFO')
                message = log_entry.get('message', str(log_entry))
                server = log_entry.get('server_name', 'Unknown')
                formatted_lines.append(f"[{timestamp}] [{server}] {level}: {message}")
        
        return "\n".join(formatted_lines[-100:])  # Limit to last 100 log entries
    
    def _create_analysis_prompt(self, formatted_logs: str, analysis_type: str, custom_prompt: Optional[str]) -> str:
        base_prompt = f"""
Analyze the following server logs for {analysis_type} insights:

LOG DATA:
{formatted_logs}

Please provide:
1. Summary of findings
2. Critical issues identified
3. Specific recommendations
4. Severity assessment (low/medium/high/critical)
5. Suggested immediate actions

Format your response as JSON with the following structure:
{{
    "summary": "Brief overview of the analysis",
    "findings": ["List of key findings"],
    "recommendations": ["List of actionable recommendations"],
    "severity": "low|medium|high|critical",
    "immediate_actions": ["List of urgent actions needed"],
    "details": "Detailed analysis explanation"
}}
"""
        
        if custom_prompt:
            base_prompt += f"\n\nAdditional context: {custom_prompt}"
        
        return base_prompt
    
    def _parse_analysis_response(self, response: str, analysis_type: str) -> Dict[str, Any]:
        """Parse and validate AI response"""
        try:
            # Try to extract JSON from response
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
            else:
                # Fallback if no JSON found
                result = {
                    "summary": response[:500],
                    "findings": ["Analysis completed"],
                    "recommendations": ["Review the detailed analysis"],
                    "severity": "medium",
                    "immediate_actions": [],
                    "details": response
                }
            
            return result
            
        except Exception as e:
            logging.error(f"Failed to parse AI response: {e}")
            return {
                "summary": "Analysis completed with parsing issues",
                "findings": ["Raw response available in details"],
                "recommendations": ["Manual review recommended"],
                "severity": "medium",
                "immediate_actions": [],
                "details": response
            }

# Initialize Local Analysis service (sans internet)
ai_service = LocalAnalysisService()

# API Endpoints

@api_router.get("/")
async def root():
    return {"message": "Plateforme de Supervision Intelligente API", "status": "active"}

# Server Management Endpoints
@api_router.post("/servers", response_model=Server)
async def create_server(server: ServerCreate):
    """Add a new server to monitor"""
    server_dict = server.dict()
    server_obj = Server(**server_dict)
    
    # Store server (exclude sensitive data from storage)
    store_dict = server_obj.dict()
    if 'password' in store_dict:
        del store_dict['password']
    
    await db.servers.insert_one(store_dict)
    return server_obj

@api_router.get("/servers", response_model=List[Server])
async def get_servers():
    """Get all monitored servers"""
    servers = await db.servers.find().to_list(length=None)
    return [Server(**server) for server in servers]

@api_router.get("/servers/{server_id}", response_model=Server)
async def get_server(server_id: str):
    """Get specific server details"""
    server = await db.servers.find_one({"id": server_id})
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    return Server(**server)

@api_router.delete("/servers/{server_id}")
async def delete_server(server_id: str):
    """Remove server from monitoring"""
    result = await db.servers.delete_one({"id": server_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Server not found")
    return {"message": "Server deleted successfully"}

# Agent Data Endpoints
@api_router.post("/agents/data")
async def receive_agent_data(agent_data: AgentData, token: str = Depends(verify_token)):
    """Receive data from monitoring agents"""
    # Store agent data
    agent_dict = agent_data.dict()
    await db.agent_data.insert_one(agent_dict)
    
    # Update server status
    await db.servers.update_one(
        {"name": agent_data.server_name},
        {
            "$set": {
                "status": "active",
                "last_seen": agent_data.timestamp,
                "updated_at": datetime.now(timezone.utc)
            }
        }
    )
    
    return {"status": "received", "timestamp": agent_data.timestamp}

@api_router.get("/agents/active")
async def get_active_agents():
    """Get list of active agents"""
    cutoff_time = datetime.now(timezone.utc) - timedelta(minutes=5)  # 5 minutes ago
    
    pipeline = [
        {"$match": {"timestamp": {"$gte": cutoff_time}}},
        {"$group": {
            "_id": "$agent_id",
            "server_name": {"$first": "$server_name"},
            "hostname": {"$first": "$hostname"},
            "last_seen": {"$max": "$timestamp"},
            "os_info": {"$first": "$os_info"}
        }}
    ]
    
    agents = await db.agent_data.aggregate(pipeline).to_list(length=None)
    return agents

# Analysis Endpoints
@api_router.post("/analysis/logs", response_model=AnalysisResult)
async def analyze_logs(request: LogAnalysisRequest, background_tasks: BackgroundTasks):
    """Analyze server logs using AI"""
    try:
        # Get logs based on request parameters
        logs_data = await get_logs_for_analysis(request.server_ids, request.time_range)
        
        if not logs_data:
            raise HTTPException(status_code=404, detail="No log data found for analysis")
        
        # Perform AI analysis
        analysis_result = await ai_service.analyze_logs(logs_data, request.analysis_type, request.custom_prompt)
        
        # Create and store analysis result
        result = AnalysisResult(
            analysis_type=request.analysis_type,
            server_ids=request.server_ids,
            summary=analysis_result.get("summary", ""),
            recommendations=analysis_result.get("recommendations", []),
            severity=analysis_result.get("severity", "medium")
        )
        
        # Store analysis result
        await db.analysis_results.insert_one(result.dict())
        
        return result
        
    except Exception as e:
        logging.error(f"Log analysis failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/analysis/results", response_model=List[AnalysisResult])
async def get_analysis_results(limit: int = 10):
    """Get recent analysis results"""
    results = await db.analysis_results.find().sort("created_at", -1).limit(limit).to_list(length=None)
    return [AnalysisResult(**result) for result in results]

# Statistics and Dashboard Endpoints
@api_router.get("/stats", response_model=SystemStats)
async def get_system_stats():
    """Get system statistics for dashboard"""
    try:
        # Count total servers
        total_servers = await db.servers.count_documents({})
        
        # Count active agents (last 5 minutes)
        cutoff_time = datetime.now(timezone.utc) - timedelta(minutes=5)
        active_agents = len(await db.agent_data.distinct("agent_id", {"timestamp": {"$gte": cutoff_time}}))
        
        # Count critical alerts (high/critical analysis results from last 24h)
        day_ago = datetime.now(timezone.utc) - timedelta(days=1)
        critical_alerts = await db.analysis_results.count_documents({
            "severity": {"$in": ["high", "critical"]},
            "created_at": {"$gte": day_ago}
        })
        
        # Calculate uptime percentage (servers seen in last hour)
        hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
        active_servers = await db.servers.count_documents({"last_seen": {"$gte": hour_ago}})
        uptime_percentage = (active_servers / max(total_servers, 1)) * 100
        
        # Get last analysis time
        last_analysis_doc = await db.analysis_results.find_one({}, sort=[("created_at", -1)])
        last_analysis = last_analysis_doc["created_at"] if last_analysis_doc else None
        
        return SystemStats(
            total_servers=total_servers,
            active_agents=active_agents,
            critical_alerts=critical_alerts,
            uptime_percentage=round(uptime_percentage, 1),
            last_analysis=last_analysis
        )
        
    except Exception as e:
        logging.error(f"Failed to get system stats: {e}")
        return SystemStats(
            total_servers=0,
            active_agents=0,
            critical_alerts=0,
            uptime_percentage=0.0
        )

@api_router.get("/scan")
async def scan_servers():
    """Trigger comprehensive server scan and analysis"""
    try:
        # Get all servers
        servers = await db.servers.find().to_list(length=None)
        
        # Get recent agent data for all servers
        hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
        recent_data = await db.agent_data.find({"timestamp": {"$gte": hour_ago}}).to_list(length=None)
        
        # Prepare logs for analysis
        logs_data = []
        for data in recent_data:
            for log_entry in data.get('logs', []):
                log_entry['server_name'] = data['server_name']
                logs_data.append(log_entry)
        
        if logs_data:
            # Perform AI analysis
            analysis_result = await ai_service.analyze_logs(logs_data, "general")
            
            # Store analysis result
            result = AnalysisResult(
                analysis_type="general",
                server_ids=[s["id"] for s in servers],
                summary=analysis_result.get("summary", ""),
                recommendations=analysis_result.get("recommendations", []),
                severity=analysis_result.get("severity", "medium")
            )
            
            await db.analysis_results.insert_one(result.dict())
            
            return {
                "status": "completed",
                "servers_scanned": len(servers),
                "logs_analyzed": len(logs_data),
                "analysis_id": result.id
            }
        else:
            return {
                "status": "no_data",
                "message": "No recent log data available for analysis"
            }
            
    except Exception as e:
        logging.error(f"Scan failed: {e}")
        raise HTTPException(status_code=500, detail=f"Scan failed: {str(e)}")

# Report Generation
@api_router.get("/report")
async def generate_report():
    """Generate comprehensive HTML report"""
    try:
        # Get system stats
        stats = await get_system_stats()
        
        # Get recent analysis results
        results = await get_analysis_results(limit=5)
        
        # Get servers
        servers = await get_servers()
        
        # Generate HTML report
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Plateforme de Supervision Intelligente - Rapport</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .header {{ background: #1a1a1a; color: white; padding: 20px; border-radius: 8px; }}
                .section {{ margin: 20px 0; padding: 15px; border: 1px solid #ddd; border-radius: 8px; }}
                .critical {{ background: #ffe6e6; }}
                .high {{ background: #fff3cd; }}
                .medium {{ background: #d4edda; }}
                .low {{ background: #f8f9fa; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Plateforme de Supervision Intelligente - Rapport</h1>
                <p>Généré le: {datetime.now(timezone.utc).strftime('%d/%m/%Y à %H:%M:%S UTC')}</p>
            </div>
            
            <div class="section">
                <h2>Vue d'ensemble du système</h2>
                <p><strong>Total Serveurs:</strong> {stats.total_servers}</p>
                <p><strong>Agents Actifs:</strong> {stats.active_agents}</p>
                <p><strong>Alertes Critiques:</strong> {stats.critical_alerts}</p>
                <p><strong>Temps de fonctionnement:</strong> {stats.uptime_percentage}%</p>
            </div>
            
            <div class="section">
                <h2>Résultats d'analyses récentes</h2>
                {"".join([f'<div class="section {r.severity}"><h3>Analyse {r.analysis_type.title()}</h3><p><strong>Résumé:</strong> {r.summary}</p><p><strong>Sévérité:</strong> {r.severity}</p><ul>{"".join([f"<li>{rec}</li>" for rec in r.recommendations])}</ul></div>' for r in results])}
            </div>
            
            <div class="section">
                <h2>Statut des serveurs</h2>
                {"".join([f'<p><strong>{s.name}</strong> ({s.host}): {s.status}</p>' for s in servers])}
            </div>
        </body>
        </html>
        """
        
        return {"html": html_content, "generated_at": datetime.now(timezone.utc)}
        
    except Exception as e:
        logging.error(f"Report generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Report generation failed: {str(e)}")

@api_router.get("/report/pdf")
async def generate_pdf_report():
    """Generate comprehensive PDF report"""
    try:
        # Get system stats
        stats = await get_system_stats()
        
        # Get recent analysis results
        results = await get_analysis_results(limit=10)
        
        # Get servers
        servers = await get_servers()
        
        # Generate enhanced HTML for PDF with better styling
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Plateforme de Supervision Intelligente - Rapport</title>
            <style>
                @page {{
                    margin: 2cm;
                    @top-center {{
                        content: "Plateforme de Supervision Intelligente";
                        font-family: Arial, sans-serif;
                        color: #666;
                    }}
                }}
                
                body {{ 
                    font-family: 'Arial', sans-serif; 
                    margin: 0; 
                    padding: 0;
                    color: #333;
                    line-height: 1.6;
                }}
                
                .header {{ 
                    background: linear-gradient(135deg, #1a1a1a, #2d2d2d);
                    color: white; 
                    padding: 30px; 
                    border-radius: 10px;
                    text-align: center;
                    margin-bottom: 30px;
                }}
                
                .header h1 {{
                    margin: 0 0 10px 0;
                    font-size: 32px;
                    font-weight: bold;
                }}
                
                .header p {{
                    margin: 0;
                    font-size: 16px;
                    opacity: 0.9;
                }}
                
                .stats-grid {{
                    display: grid;
                    grid-template-columns: repeat(4, 1fr);
                    gap: 20px;
                    margin: 30px 0;
                }}
                
                .stat-card {{
                    background: #f8f9fa;
                    padding: 20px;
                    border-radius: 10px;
                    text-align: center;
                    border-left: 4px solid #007bff;
                }}
                
                .stat-card.critical {{
                    border-left-color: #dc3545;
                }}
                
                .stat-card.success {{
                    border-left-color: #28a745;
                }}
                
                .stat-card.warning {{
                    border-left-color: #ffc107;
                }}
                
                .stat-number {{
                    font-size: 28px;
                    font-weight: bold;
                    color: #2c3e50;
                    margin-bottom: 5px;
                }}
                
                .stat-label {{
                    font-size: 14px;
                    color: #6c757d;
                    font-weight: 500;
                }}
                
                .section {{ 
                    margin: 30px 0; 
                    padding: 25px; 
                    border: 1px solid #e0e0e0; 
                    border-radius: 10px;
                    background: white;
                    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                }}
                
                .section h2 {{
                    color: #2c3e50;
                    border-bottom: 2px solid #007bff;
                    padding-bottom: 10px;
                    margin-top: 0;
                }}
                
                .analysis-item {{
                    background: #f8f9fa;
                    margin: 15px 0;
                    padding: 20px;
                    border-radius: 8px;
                    border-left: 4px solid #007bff;
                }}
                
                .analysis-item.critical {{ 
                    background: #ffe6e6; 
                    border-left-color: #dc3545;
                }}
                
                .analysis-item.high {{ 
                    background: #fff3cd; 
                    border-left-color: #ffc107;
                }}
                
                .analysis-item.medium {{ 
                    background: #d4edda; 
                    border-left-color: #28a745;
                }}
                
                .analysis-item.low {{ 
                    background: #e2e3e5; 
                    border-left-color: #6c757d;
                }}
                
                .analysis-header {{
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    margin-bottom: 15px;
                }}
                
                .analysis-title {{
                    font-weight: bold;
                    font-size: 18px;
                    color: #2c3e50;
                }}
                
                .severity-badge {{
                    padding: 5px 12px;
                    border-radius: 20px;
                    font-size: 12px;
                    font-weight: bold;
                    text-transform: uppercase;
                    color: white;
                }}
                
                .severity-badge.critical {{ background: #dc3545; }}
                .severity-badge.high {{ background: #ffc107; color: #000; }}
                .severity-badge.medium {{ background: #28a745; }}
                .severity-badge.low {{ background: #6c757d; }}
                
                .recommendations {{
                    margin-top: 15px;
                }}
                
                .recommendations h4 {{
                    color: #495057;
                    margin-bottom: 10px;
                }}
                
                .recommendations ul {{
                    padding-left: 20px;
                }}
                
                .recommendations li {{
                    margin-bottom: 8px;
                    line-height: 1.5;
                }}
                
                .server-list {{
                    display: grid;
                    grid-template-columns: repeat(2, 1fr);
                    gap: 15px;
                }}
                
                .server-item {{
                    background: #f8f9fa;
                    padding: 15px;
                    border-radius: 8px;
                    border-left: 4px solid #007bff;
                }}
                
                .server-item.active {{ border-left-color: #28a745; }}
                .server-item.inactive {{ border-left-color: #6c757d; }}
                .server-item.error {{ border-left-color: #dc3545; }}
                
                .server-name {{
                    font-weight: bold;
                    color: #2c3e50;
                }}
                
                .server-details {{
                    font-size: 14px;
                    color: #6c757d;
                    margin-top: 5px;
                }}
                
                .footer {{
                    margin-top: 50px;
                    text-align: center;
                    color: #6c757d;
                    font-size: 14px;
                    padding: 20px;
                    border-top: 1px solid #e0e0e0;
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>🛡️ Plateforme de Supervision Intelligente</h1>
                <p>Rapport d'analyse généré le {datetime.now(timezone.utc).strftime('%d/%m/%Y à %H:%M:%S UTC')}</p>
            </div>
            
            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-number">{stats.total_servers}</div>
                    <div class="stat-label">Serveurs Total</div>
                </div>
                <div class="stat-card success">
                    <div class="stat-number">{stats.active_agents}</div>
                    <div class="stat-label">Agents Actifs</div>
                </div>
                <div class="stat-card critical">
                    <div class="stat-number">{stats.critical_alerts}</div>
                    <div class="stat-label">Alertes Critiques</div>
                </div>
                <div class="stat-card warning">
                    <div class="stat-number">{stats.uptime_percentage}%</div>
                    <div class="stat-label">Temps de Fonctionnement</div>
                </div>
            </div>
            
            <div class="section">
                <h2>📊 Résultats d'Analyses IA Récentes</h2>
                {''.join([f'''
                    <div class="analysis-item {r.severity}">
                        <div class="analysis-header">
                            <div class="analysis-title">🤖 Analyse {r.analysis_type.title()}</div>
                            <div class="severity-badge {r.severity}">{r.severity}</div>
                        </div>
                        {''.join([f'<p style="margin-bottom: 10px;"><strong>🖥️ Serveur impacté:</strong> <span style="color: #dc3545; font-weight: bold;">{next((s.name for s in servers if s.id == sid), "Serveur inconnu")}</span> ({next((s.host for s in servers if s.id == sid), "IP inconnue")})</p>' for sid in r.server_ids]) if r.server_ids else '<p style="margin-bottom: 10px;"><strong>🖥️ Analyse:</strong> Globale (tous les serveurs)</p>'}
                        <p><strong>Résumé:</strong> {r.summary}</p>
                        <div class="recommendations">
                            <h4>💡 Recommandations IA:</h4>
                            <ul>
                                {"".join([f"<li>{rec}</li>" for rec in r.recommendations])}
                            </ul>
                        </div>
                        <p style="margin-top: 15px; font-size: 12px; color: #6c757d;">
                            📅 {r.created_at.strftime('%d/%m/%Y à %H:%M') if hasattr(r.created_at, 'strftime') else r.created_at}
                        </p>
                    </div>
                ''' for r in results])}
            </div>
            
            <div class="section">
                <h2>🖥️ Statut des Serveurs</h2>
                <div class="server-list">
                    {''.join([f'''
                        <div class="server-item {s.status}">
                            <div class="server-name">{s.name}</div>
                            <div class="server-details">
                                📍 {s.host}<br>
                                💻 OS: {s.os_type}<br>
                                🔄 Statut: {s.status}<br>
                                🕐 Dernière vue: {s.last_seen.strftime('%d/%m/%Y %H:%M') if s.last_seen else 'Jamais'}
                            </div>
                        </div>
                    ''' for s in servers])}
                </div>
            </div>
            
            <div class="footer">
                <p>Ce rapport a été généré automatiquement par la Plateforme de Supervision Intelligente</p>
                <p>Analyse alimentée par Claude Sonnet 4 • Infrastructure monitoring en temps réel</p>
            </div>
        </body>
        </html>
        """
        
        # Generate PDF using WeasyPrint
        font_config = FontConfiguration()
        html_doc = HTML(string=html_content)
        
        # Create PDF in memory
        pdf_buffer = io.BytesIO()
        html_doc.write_pdf(pdf_buffer, font_config=font_config)
        pdf_buffer.seek(0)
        
        # Return PDF as streaming response
        return StreamingResponse(
            io.BytesIO(pdf_buffer.getvalue()),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename=rapport-supervision-{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
            }
        )
        
    except Exception as e:
        logging.error(f"PDF report generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"PDF report generation failed: {str(e)}")

# Helper Functions
async def get_logs_for_analysis(server_ids: List[str], time_range: str) -> List[Dict]:
    """Get logs for analysis based on criteria"""
    time_filters = {
        "last_hour": datetime.now(timezone.utc) - timedelta(hours=1),
        "last_24h": datetime.now(timezone.utc) - timedelta(days=1),
        "last_week": datetime.now(timezone.utc) - timedelta(weeks=1)
    }
    
    cutoff_time = time_filters.get(time_range, time_filters["last_hour"])
    
    query = {"timestamp": {"$gte": cutoff_time}}
    if server_ids:
        # Get server names for the provided IDs
        servers = await db.servers.find({"id": {"$in": server_ids}}).to_list(length=None)
        server_names = [s["name"] for s in servers]
        if server_names:
            query["server_name"] = {"$in": server_names}
    
    agent_data = await db.agent_data.find(query).to_list(length=None)
    
    logs_data = []
    for data in agent_data:
        for log_entry in data.get('logs', []):
            log_entry['server_name'] = data['server_name']
            log_entry['agent_id'] = data['agent_id']
            logs_data.append(log_entry)
    
    return logs_data

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)