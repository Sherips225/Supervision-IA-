import React, { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route } from "react-router-dom";
import axios from "axios";
import "./App.css";

// Components
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./components/ui/card";
import { Button } from "./components/ui/button";
import { Badge } from "./components/ui/badge";
import { Input } from "./components/ui/input";
import { Label } from "./components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./components/ui/tabs";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "./components/ui/dialog";
import { Alert, AlertDescription } from "./components/ui/alert";
import { Progress } from "./components/ui/progress";
import { Separator } from "./components/ui/separator";
import { useToast } from "./hooks/use-toast";
import { Toaster } from "./components/ui/sonner";

// Icons
import { 
  Server, 
  Activity, 
  AlertTriangle, 
  CheckCircle, 
  XCircle, 
  Plus, 
  Scan, 
  Brain, 
  FileText, 
  Trash2,
  Monitor,
  Shield,
  Zap,
  TrendingUp,
  RefreshCw,
  Download,
  ExternalLink,
  MessageSquare
} from "lucide-react";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Main Dashboard Component
const Dashboard = () => {
  const [stats, setStats] = useState(null);
  const [servers, setServers] = useState([]);
  const [agents, setAgents] = useState([]);
  const [analysisResults, setAnalysisResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('dashboard');
  const { toast } = useToast();

  // Fetch system statistics
  const fetchStats = async () => {
    try {
      const response = await axios.get(`${API}/stats`);
      setStats(response.data);
    } catch (error) {
      console.error('Failed to fetch stats:', error);
      toast({
        title: "Error",
        description: "Failed to fetch system statistics",
        variant: "destructive"
      });
    }
  };

  // Fetch servers
  const fetchServers = async () => {
    try {
      const response = await axios.get(`${API}/servers`);
      setServers(response.data);
    } catch (error) {
      console.error('Failed to fetch servers:', error);
    }
  };

  // Fetch active agents
  const fetchAgents = async () => {
    try {
      const response = await axios.get(`${API}/agents/active`);
      setAgents(response.data);
    } catch (error) {
      console.error('Failed to fetch agents:', error);
    }
  };

  // Fetch analysis results
  const fetchAnalysisResults = async () => {
    try {
      const response = await axios.get(`${API}/analysis/results`);
      setAnalysisResults(response.data);
    } catch (error) {
      console.error('Failed to fetch analysis results:', error);
    }
  };

  // Trigger comprehensive scan
  const triggerScan = async () => {
    setLoading(true);
    try {
      const response = await axios.get(`${API}/scan`);
      toast({
        title: "Scan Completed",
        description: `Scanned ${response.data.servers_scanned} servers, analyzed ${response.data.logs_analyzed} logs`,
      });
      await fetchAll();
    } catch (error) {
      toast({
        title: "Scan Failed",
        description: error.response?.data?.detail || "Failed to perform scan",
        variant: "destructive"
      });
    } finally {
      setLoading(false);
    }
  };

  // Function to open ChatGPT with structured analysis prompt
  const openChatGPTAnalysis = (result) => {
    const prompt = `# Analyse et Implémentation Step-by-Step des Recommandations de Sécurité

## 📊 Contexte de l'Analyse
**Type d'analyse :** ${result.analysis_type}
**Niveau de sévérité :** ${result.severity}
**Date :** ${new Date(result.created_at).toLocaleString()}

## 🖥️ Serveur(s) Impacté(s)
${result.server_ids && result.server_ids.length > 0 ? 
  result.server_ids.map(serverId => {
    const server = servers.find(s => s.id === serverId);
    return `- **${server ? server.name : 'Serveur inconnu'}** (${server ? server.host : 'IP inconnue'}) - OS: ${server ? server.os_type : 'inconnu'}`;
  }).join('\n') 
  : '- Analyse globale de tous les serveurs'
}

## 🔍 Résumé des Problèmes Identifiés
${result.summary}

## 📋 Recommandations IA à Implémenter

${result.recommendations.map((rec, index) => `${index + 1}. ${rec}`).join('\n')}

## 🎯 Demande Spécifique

Peux-tu m'aider à créer un plan d'action détaillé step-by-step pour implémenter ces Recommandations IA de sécurité ? 

Pour chaque recommandation IA, j'aimerais :
- **Étapes détaillées** d'implémentation
- **Commandes exactes** à exécuter (Linux/Windows selon le cas)
- **Fichiers de configuration** à modifier
- **Tests de vérification** pour s'assurer que c'est bien appliqué
- **Priorité d'exécution** (critique, important, optionnel)
- **Temps estimé** pour chaque tâche
- **Risques potentiels** et précautions à prendre

Merci de structurer le plan de manière claire et actionnable pour un administrateur système selon ces Recommandations IA.`;

    const encodedPrompt = encodeURIComponent(prompt);
    const chatgptUrl = `https://chat.openai.com/?q=${encodedPrompt}`;
    
    window.open(chatgptUrl, '_blank');
  };

  // Generate PDF report
  const generatePDFReport = async () => {
    try {
      const response = await axios.get(`${API}/report/pdf`, {
        responseType: 'blob'
      });
      
      const blob = new Blob([response.data], { type: 'application/pdf' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `rapport-supervision-${new Date().toISOString().split('T')[0]}.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
      
      toast({
        title: "Rapport PDF Généré",
        description: "Le rapport PDF professionnel a été téléchargé",
      });
    } catch (error) {
      toast({
        title: "Erreur de Rapport",
        description: "Échec de la génération du rapport PDF",
        variant: "destructive"
      });
    }
  };

  const fetchAll = async () => {
    await Promise.all([
      fetchStats(),
      fetchServers(),
      fetchAgents(),
      fetchAnalysisResults()
    ]);
  };

  useEffect(() => {
    fetchAll();
    const interval = setInterval(fetchAll, 30000); // Refresh every 30 seconds
    return () => clearInterval(interval);
  }, []);

  const getSeverityColor = (severity) => {
    const colors = {
      low: 'bg-green-900/20 text-green-400 border-green-400',
      medium: 'bg-yellow-900/20 text-yellow-400 border-yellow-400',
      high: 'bg-orange-900/20 text-orange-400 border-orange-400',
      critical: 'bg-red-900/20 text-red-400 border-red-400'
    };
    return colors[severity] || colors.medium;
  };

  const getServerStatusColor = (status) => {
    const colors = {
      active: 'text-green-400',
      inactive: 'text-gray-400',
      error: 'text-red-400'
    };
    return colors[status] || colors.inactive;
  };

  return (
    <div className="min-h-screen bg-gray-900 text-gray-100">
      {/* Navigation Header */}
      <div className="border-b border-gray-800 bg-black/50 backdrop-blur-sm">
        <div className="container mx-auto px-4">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center space-x-4">
              <Monitor className="w-8 h-8 text-blue-400" />
              <h1 className="text-xl font-bold bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text text-transparent">
                Plateforme de Supervision Intelligente
              </h1>
            </div>
            <div className="flex items-center space-x-4">
              <Button
                onClick={triggerScan}
                disabled={loading}
                className="bg-blue-600 hover:bg-blue-700 text-white"
                data-testid="scan-servers-btn"
              >
                {loading ? <RefreshCw className="w-4 h-4 animate-spin mr-2" /> : <Scan className="w-4 h-4 mr-2" />}
                {loading ? 'Analyse en cours...' : 'Scanner Serveurs'}
              </Button>
              <Button
                onClick={generatePDFReport}
                className="bg-gradient-to-r from-red-600 to-orange-600 hover:from-red-700 hover:to-orange-700 text-white font-medium shadow-lg hover:shadow-xl transform hover:scale-105 transition-all duration-300"
                data-testid="generate-pdf-report-btn"
              >
                <Download className="w-4 h-4 mr-2" />
                Rapport PDF
              </Button>
            </div>
          </div>
        </div>
      </div>

      <div className="container mx-auto px-4 py-8">
        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList className="bg-gray-800 border-gray-700">
            <TabsTrigger value="dashboard" className="data-[state=active]:bg-gray-700">
              <Activity className="w-4 h-4 mr-2" />
              Dashboard
            </TabsTrigger>
            <TabsTrigger value="servers" className="data-[state=active]:bg-gray-700">
              <Server className="w-4 h-4 mr-2" />
              Servers
            </TabsTrigger>
            <TabsTrigger value="analysis" className="data-[state=active]:bg-gray-700">
              <Brain className="w-4 h-4 mr-2" />
              AI Analysis
            </TabsTrigger>
          </TabsList>

          {/* Dashboard Tab */}
          <TabsContent value="dashboard" className="space-y-6">
            {/* Stats Cards */}
            {stats && (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                <Card className="bg-gray-800 border-gray-700">
                  <CardHeader className="pb-2">
                    <CardTitle className="flex items-center text-sm font-medium text-gray-400">
                      <Server className="w-4 h-4 mr-2" />
                      Total Servers
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-bold text-white" data-testid="total-servers-count">
                      {stats.total_servers}
                    </div>
                  </CardContent>
                </Card>

                <Card className="bg-gray-800 border-gray-700">
                  <CardHeader className="pb-2">
                    <CardTitle className="flex items-center text-sm font-medium text-gray-400">
                      <Activity className="w-4 h-4 mr-2" />
                      Active Agents
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-bold text-green-400" data-testid="active-agents-count">
                      {stats.active_agents}
                    </div>
                  </CardContent>
                </Card>

                <Card className="bg-gray-800 border-gray-700">
                  <CardHeader className="pb-2">
                    <CardTitle className="flex items-center text-sm font-medium text-gray-400">
                      <AlertTriangle className="w-4 h-4 mr-2" />
                      Critical Alerts
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-bold text-red-400" data-testid="critical-alerts-count">
                      {stats.critical_alerts}
                    </div>
                  </CardContent>
                </Card>

                <Card className="bg-gray-800 border-gray-700">
                  <CardHeader className="pb-2">
                    <CardTitle className="flex items-center text-sm font-medium text-gray-400">
                      <TrendingUp className="w-4 h-4 mr-2" />
                      Uptime
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-bold text-blue-400" data-testid="uptime-percentage">
                      {stats.uptime_percentage}%
                    </div>
                    <Progress 
                      value={stats.uptime_percentage} 
                      className="mt-2 bg-gray-700"
                    />
                  </CardContent>
                </Card>
              </div>
            )}

            {/* Recent Analysis Results */}
            <Card className="bg-gray-800 border-gray-700">
              <CardHeader>
                <CardTitle className="flex items-center">
                  <Brain className="w-5 h-5 mr-2 text-purple-400" />
                  Recent AI Analysis
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  {analysisResults.length > 0 ? (
                    analysisResults.slice(0, 3).map((result) => (
                      <div key={result.id} className="p-4 bg-gray-900 rounded-lg border border-gray-700">
                        <div className="flex items-center justify-between mb-2">
                          <h4 className="font-medium capitalize">{result.analysis_type} Analysis</h4>
                          <div className="flex items-center space-x-2">
                            {result.analysis_type === 'general' && (
                              <Button
                                onClick={() => {
                                  toast({
                                    title: "Guide Disponible",
                                    description: "Voir les détails dans l'onglet AI Analysis",
                                  });
                                }}
                                size="sm"
                                className="relative overflow-hidden bg-gradient-to-r from-green-500 to-teal-500 hover:from-green-600 hover:to-teal-600 text-white text-xs px-3 py-1 h-7 font-medium shadow-md hover:shadow-lg transform hover:scale-110 transition-all duration-200 border-0"
                                data-testid="local-guide-dashboard-btn"
                              >
                                <div className="absolute inset-0 bg-gradient-to-r from-white/0 via-white/30 to-white/0 translate-x-[-100%] hover:translate-x-[100%] transition-transform duration-500"></div>
                                <FileText className="w-3 h-3 mr-1 relative z-10" />
                                <span className="relative z-10">Guide</span>
                              </Button>
                            )}
                            <Badge className={getSeverityColor(result.severity)}>
                              {result.severity}
                            </Badge>
                          </div>
                        </div>
                        {/* Serveurs impactés - Dashboard */}
                        {result.server_ids && result.server_ids.length > 0 && (
                          <div className="flex items-center space-x-1 mb-2">
                            <Server className="w-3 h-3 text-orange-400" />
                            <span className="text-xs text-gray-400">Impacte:</span>
                            <div className="flex space-x-1">
                              {result.server_ids.slice(0, 2).map((serverId, index) => {
                                const server = servers.find(s => s.id === serverId);
                                return (
                                  <span key={serverId} className="px-1 py-0.5 bg-orange-900/20 text-orange-300 text-xs rounded border border-orange-600/20">
                                    {server ? server.name : `S${index + 1}`}
                                  </span>
                                );
                              })}
                              {result.server_ids.length > 2 && (
                                <span className="text-xs text-gray-500">+{result.server_ids.length - 2}</span>
                              )}
                            </div>
                          </div>
                        )}
                        <p className="text-gray-300 text-sm mb-2">{result.summary}</p>
                        <p className="text-xs text-gray-500">
                          {new Date(result.created_at).toLocaleString()}
                        </p>
                      </div>
                    ))
                  ) : (
                    <p className="text-gray-500 text-center py-8">No analysis results available</p>
                  )}
                </div>
              </CardContent>
            </Card>

            {/* Active Agents */}
            <Card className="bg-gray-800 border-gray-700">
              <CardHeader>
                <CardTitle className="flex items-center">
                  <Activity className="w-5 h-5 mr-2 text-green-400" />
                  Active Monitoring Agents
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {agents.map((agent) => (
                    <div key={agent._id} className="p-4 bg-gray-900 rounded-lg border border-gray-700">
                      <div className="flex items-center justify-between mb-2">
                        <h4 className="font-medium">{agent.hostname}</h4>
                        <CheckCircle className="w-4 h-4 text-green-400" />
                      </div>
                      <p className="text-sm text-gray-400">{agent.server_name}</p>
                      <p className="text-xs text-gray-500">
                        Last seen: {new Date(agent.last_seen).toLocaleString()}
                      </p>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Servers Tab */}
          <TabsContent value="servers" className="space-y-6" data-testid="servers-tab-content">
            <div className="flex justify-between items-center">
              <h2 className="text-2xl font-bold">Server Management</h2>
              <AddServerDialog onServerAdded={fetchServers} />
            </div>

            {servers.length === 0 ? (
              <Card className="bg-gray-800 border-gray-700">
                <CardContent className="text-center py-12">
                  <Server className="w-16 h-16 mx-auto text-gray-600 mb-4" />
                  <h3 className="text-xl font-semibold text-gray-300 mb-2">No Servers Added</h3>
                  <p className="text-gray-500 mb-4">Start monitoring your infrastructure by adding your first server</p>
                  <AddServerDialog onServerAdded={fetchServers} />
                </CardContent>
              </Card>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-6">
                {servers.map((server) => (
                  <Card key={server.id} className="bg-gray-800 border-gray-700">
                    <CardHeader>
                      <div className="flex items-center justify-between">
                        <CardTitle className="flex items-center">
                          <Server className="w-5 h-5 mr-2" />
                          {server.name}
                        </CardTitle>
                        <Badge className={getServerStatusColor(server.status)}>
                          {server.status}
                        </Badge>
                      </div>
                      <CardDescription>{server.host}</CardDescription>
                    </CardHeader>
                    <CardContent>
                      <div className="space-y-2 text-sm">
                        <div className="flex justify-between">
                          <span className="text-gray-400">OS:</span>
                          <span>{server.os_type}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-400">Last Seen:</span>
                          <span>
                            {server.last_seen 
                              ? new Date(server.last_seen).toLocaleString()
                              : 'Never'
                            }
                          </span>
                        </div>
                        {server.tags && server.tags.length > 0 && (
                          <div className="flex flex-wrap gap-1 mt-2">
                            {server.tags.map((tag) => (
                              <Badge key={tag} variant="outline" className="text-xs">
                                {tag}
                              </Badge>
                            ))}
                          </div>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>

          {/* Analysis Tab */}
          <TabsContent value="analysis" className="space-y-6" data-testid="analysis-tab-content">
            <div className="flex justify-between items-center">
              <h2 className="text-2xl font-bold">AI-Powered Analysis</h2>
              <AnalysisDialog onAnalysisCompleted={fetchAnalysisResults} servers={servers} />
            </div>

            {analysisResults.length === 0 ? (
              <Card className="bg-gray-800 border-gray-700">
                <CardContent className="text-center py-12">
                  <Brain className="w-16 h-16 mx-auto text-purple-600 mb-4" />
                  <h3 className="text-xl font-semibold text-gray-300 mb-2">No Analysis Results</h3>
                  <p className="text-gray-500 mb-4">Start your first AI-powered log analysis to identify security threats and performance issues</p>
                  <AnalysisDialog onAnalysisCompleted={fetchAnalysisResults} servers={servers} />
                </CardContent>
              </Card>
            ) : (
              <div className="space-y-4">
                {analysisResults.map((result) => (
                  <Card key={result.id} className="bg-gray-800 border-gray-700">
                    <CardHeader>
                      <div className="flex items-center justify-between">
                        <CardTitle className="flex items-center capitalize">
                          <Brain className="w-5 h-5 mr-2 text-purple-400" />
                          {result.analysis_type} Analysis
                        </CardTitle>
                        <div className="flex items-center space-x-2">
                          {result.analysis_type === 'general' && (
                            <Button
                              onClick={() => {
                                toast({
                                  title: "Guide Local Disponible",
                                  description: "Consultez les recommandations détaillées ci-dessous",
                                });
                              }}
                              size="sm"
                              className="relative overflow-hidden bg-gradient-to-r from-green-600 via-teal-600 to-blue-600 hover:from-green-700 hover:via-teal-700 hover:to-blue-700 text-white font-medium shadow-lg hover:shadow-xl transform hover:scale-105 transition-all duration-300 border-0"
                              data-testid="local-guide-btn"
                            >
                              <div className="absolute inset-0 bg-gradient-to-r from-white/0 via-white/20 to-white/0 translate-x-[-100%] hover:translate-x-[100%] transition-transform duration-700"></div>
                              <FileText className="w-4 h-4 mr-2" />
                              <span className="relative z-10">Guide Local</span>
                            </Button>
                          )}
                          <Badge className={getSeverityColor(result.severity)}>
                            {result.severity}
                          </Badge>
                          <span className="text-sm text-gray-500">
                            {new Date(result.created_at).toLocaleString()}
                          </span>
                        </div>
                      </div>
                    </CardHeader>
                    <CardContent>
                      <div className="space-y-4">
                        {/* Serveurs impactés */}
                        {result.server_ids && result.server_ids.length > 0 && (
                          <div className="flex items-center space-x-2 mb-3">
                            <Server className="w-4 h-4 text-orange-400" />
                            <span className="text-sm text-gray-400">Serveur(s) impacté(s):</span>
                            <div className="flex space-x-1">
                              {result.server_ids.map((serverId, index) => {
                                const server = servers.find(s => s.id === serverId);
                                return (
                                  <span key={serverId} className="px-2 py-1 bg-orange-900/30 text-orange-300 text-xs rounded-md border border-orange-600/30">
                                    {server ? server.name : `Serveur ${index + 1}`}
                                  </span>
                                );
                              })}
                            </div>
                          </div>
                        )}
                        
                        <div>
                          <h4 className="font-medium mb-2">Résumé</h4>
                          <p className="text-gray-300">{result.summary}</p>
                        </div>
                        
                        {result.recommendations && result.recommendations.length > 0 && (
                          <div>
                            <h4 className="font-medium mb-2">Recommandations IA</h4>
                            <ul className="space-y-1">
                              {result.recommendations.map((rec, index) => (
                                <li key={index} className="text-gray-300 text-sm flex items-start">
                                  <CheckCircle className="w-3 h-3 mr-2 mt-0.5 text-green-400 flex-shrink-0" />
                                  {rec}
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>
        </Tabs>
      </div>

      <Toaster />
    </div>
  );
};

// Add Server Dialog Component
const AddServerDialog = ({ onServerAdded }) => {
  const [open, setOpen] = useState(false);
  const [formData, setFormData] = useState({
    name: '',
    host: '',
    os_type: 'linux',
    description: '',
    username: '',
    password: ''
  });
  const [loading, setLoading] = useState(false);
  const { toast } = useToast();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      await axios.post(`${API}/servers`, formData);
      toast({
        title: "Server Added",
        description: `${formData.name} has been added successfully`,
      });
      setOpen(false);
      setFormData({
        name: '',
        host: '',
        os_type: 'linux',
        description: '',
        username: '',
        password: ''
      });
      onServerAdded();
    } catch (error) {
      toast({
        title: "Error",
        description: error.response?.data?.detail || "Failed to add server",
        variant: "destructive"
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button className="bg-blue-600 hover:bg-blue-700" data-testid="add-server-btn">
          <Plus className="w-4 h-4 mr-2" />
          Add Server
        </Button>
      </DialogTrigger>
      <DialogContent className="bg-gray-800 border-gray-700 text-white">
        <DialogHeader>
          <DialogTitle>Add New Server</DialogTitle>
          <DialogDescription className="text-gray-400">
            Add a server to your monitoring network
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="name">Server Name</Label>
              <Input
                id="name"
                value={formData.name}
                onChange={(e) => setFormData(prev => ({ ...prev, name: e.target.value }))}
                className="bg-gray-700 border-gray-600"
                required
                data-testid="server-name-input"
              />
            </div>
            <div>
              <Label htmlFor="host">Host/IP Address</Label>
              <Input
                id="host"
                value={formData.host}
                onChange={(e) => setFormData(prev => ({ ...prev, host: e.target.value }))}
                className="bg-gray-700 border-gray-600"
                required
                data-testid="server-host-input"
              />
            </div>
          </div>

          <div>
            <Label htmlFor="os_type">Operating System</Label>
            <Select
              value={formData.os_type}
              onValueChange={(value) => setFormData(prev => ({ ...prev, os_type: value }))}
            >
              <SelectTrigger className="bg-gray-700 border-gray-600">
                <SelectValue />
              </SelectTrigger>
              <SelectContent className="bg-gray-700 border-gray-600">
                <SelectItem value="linux">Linux</SelectItem>
                <SelectItem value="windows">Windows</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div>
            <Label htmlFor="description">Description (Optional)</Label>
            <Input
              id="description"
              value={formData.description}
              onChange={(e) => setFormData(prev => ({ ...prev, description: e.target.value }))}
              className="bg-gray-700 border-gray-600"
              data-testid="server-description-input"
            />
          </div>

          <Separator className="bg-gray-700" />

          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="username">Username (Optional)</Label>
              <Input
                id="username"
                value={formData.username}
                onChange={(e) => setFormData(prev => ({ ...prev, username: e.target.value }))}
                className="bg-gray-700 border-gray-600"
                data-testid="server-username-input"
              />
            </div>
            <div>
              <Label htmlFor="password">Password (Optional)</Label>
              <Input
                id="password"
                type="password"
                value={formData.password}
                onChange={(e) => setFormData(prev => ({ ...prev, password: e.target.value }))}
                className="bg-gray-700 border-gray-600"
                data-testid="server-password-input"
              />
            </div>
          </div>

          <div className="flex justify-end space-x-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setOpen(false)}
              className="border-gray-600 hover:bg-gray-700"
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={loading}
              className="bg-blue-600 hover:bg-blue-700"
              data-testid="add-server-submit-btn"
            >
              {loading ? 'Adding...' : 'Add Server'}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
};

// Analysis Dialog Component
const AnalysisDialog = ({ onAnalysisCompleted, servers }) => {
  const [open, setOpen] = useState(false);
  const [formData, setFormData] = useState({
    server_ids: [],
    analysis_type: 'security',
    time_range: 'last_hour',
    custom_prompt: ''
  });
  const [loading, setLoading] = useState(false);
  const { toast } = useToast();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      const response = await axios.post(`${API}/analysis/logs`, formData);
      toast({
        title: "Analysis Completed",
        description: `AI analysis completed with ${response.data.severity} severity`,
      });
      setOpen(false);
      setFormData({
        server_ids: [],
        analysis_type: 'security',
        time_range: 'last_hour',
        custom_prompt: ''
      });
      onAnalysisCompleted();
    } catch (error) {
      toast({
        title: "Analysis Failed",
        description: error.response?.data?.detail || "Failed to perform analysis",
        variant: "destructive"
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button className="bg-purple-600 hover:bg-purple-700" data-testid="start-analysis-btn">
          <Brain className="w-4 h-4 mr-2" />
          Start Analysis
        </Button>
      </DialogTrigger>
      <DialogContent className="bg-gray-800 border-gray-700 text-white max-w-2xl">
        <DialogHeader>
          <DialogTitle>AI Log Analysis</DialogTitle>
          <DialogDescription className="text-gray-400">
            Analyze server logs using Claude Sonnet 4 AI
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="analysis_type">Analysis Type</Label>
              <Select
                value={formData.analysis_type}
                onValueChange={(value) => setFormData(prev => ({ ...prev, analysis_type: value }))}
              >
                <SelectTrigger className="bg-gray-700 border-gray-600">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="bg-gray-700 border-gray-600">
                  <SelectItem value="security">Security Analysis</SelectItem>
                  <SelectItem value="performance">Performance Analysis</SelectItem>
                  <SelectItem value="troubleshooting">Troubleshooting</SelectItem>
                  <SelectItem value="general">General Analysis</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label htmlFor="time_range">Time Range</Label>
              <Select
                value={formData.time_range}
                onValueChange={(value) => setFormData(prev => ({ ...prev, time_range: value }))}
              >
                <SelectTrigger className="bg-gray-700 border-gray-600">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="bg-gray-700 border-gray-600">
                  <SelectItem value="last_hour">Last Hour</SelectItem>
                  <SelectItem value="last_24h">Last 24 Hours</SelectItem>
                  <SelectItem value="last_week">Last Week</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div>
            <Label htmlFor="custom_prompt">Custom Analysis Prompt (Optional)</Label>
            <Input
              id="custom_prompt"
              value={formData.custom_prompt}
              onChange={(e) => setFormData(prev => ({ ...prev, custom_prompt: e.target.value }))}
              className="bg-gray-700 border-gray-600"
              placeholder="Additional context for AI analysis..."
              data-testid="analysis-custom-prompt-input"
            />
          </div>

          <div className="flex justify-end space-x-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setOpen(false)}
              className="border-gray-600 hover:bg-gray-700"
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={loading}
              className="bg-purple-600 hover:bg-purple-700"
              data-testid="start-analysis-submit-btn"
            >
              {loading ? 'Analyzing...' : 'Start Analysis'}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
};

// Main App Component
function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Dashboard />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;