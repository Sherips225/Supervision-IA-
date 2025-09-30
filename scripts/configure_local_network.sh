#!/bin/bash

# Configuration pour réseau local - Plateforme de Supervision Intelligente
# Script pour adapter l'application à un environnement local sans internet

echo "🔧 Configuration de la Plateforme de Supervision Intelligente pour réseau local"
echo "=============================================================================="

# Demander l'IP locale du serveur
echo ""
echo "📡 Configuration réseau:"
read -p "Entrez l'IP locale de ce serveur (ex: 192.168.1.100): " LOCAL_IP

# Valider l'IP
if [[ ! $LOCAL_IP =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]]; then
    echo "❌ IP invalide. Utilisation de localhost par défaut."
    LOCAL_IP="localhost"
fi

echo "✅ IP configurée: $LOCAL_IP"
echo ""

# 1. Mettre à jour la configuration frontend
echo "🎨 Configuration du frontend..."
sed -i "s|https://app-creator-595.preview.emergentagent.com|http://$LOCAL_IP:3000|g" /app/frontend/.env
echo "REACT_APP_BACKEND_URL=http://$LOCAL_IP:8001" > /app/frontend/.env
echo "WDS_SOCKET_PORT=443" >> /app/frontend/.env
echo "✅ Frontend configuré pour http://$LOCAL_IP:8001"

# 2. Mettre à jour les scripts d'agents Linux
echo ""
echo "🐧 Mise à jour des agents Linux..."
sed -i "s|https://app-creator-595.preview.emergentagent.com/api|http://$LOCAL_IP:8001/api|g" /app/backend/agents/install_agent_linux.sh
echo "✅ Agents Linux configurés"

# 3. Mettre à jour les scripts d'agents Windows
echo ""
echo "🪟 Mise à jour des agents Windows..."
sed -i "s|https://app-creator-595.preview.emergentagent.com/api|http://$LOCAL_IP:8001/api|g" /app/backend/agents/install_agent_windows.ps1
echo "✅ Agents Windows configurés"

# 4. Créer un guide d'installation pour réseau local
echo ""
echo "📋 Création du guide d'installation..."
cat > /app/INSTALLATION_RESEAU_LOCAL.md << EOF
# 🏠 Installation Réseau Local - Plateforme de Supervision Intelligente

## 📡 Configuration Réseau
- **Serveur principal**: $LOCAL_IP
- **Port backend**: 8001
- **Port frontend**: 3000
- **Mode**: Local (sans internet)

## 🚀 Démarrage de la Plateforme

1. **Démarrer les services:**
   \`\`\`bash
   sudo supervisorctl restart all
   \`\`\`

2. **Accéder à l'interface:**
   - Interface web: http://$LOCAL_IP:3000
   - API backend: http://$LOCAL_IP:8001/api

## 🖥️ Installation des Agents

### Agent Linux
\`\`\`bash
# Sur chaque serveur Linux à surveiller:
wget http://$LOCAL_IP:8001/agents/install_agent_linux.sh
chmod +x install_agent_linux.sh
sudo ./install_agent_linux.sh
\`\`\`

### Agent Windows
\`\`\`powershell
# Sur chaque serveur Windows à surveiller (PowerShell Admin):
Invoke-WebRequest -Uri "http://$LOCAL_IP:8001/agents/install_agent_windows.ps1" -OutFile "install_windows.ps1"
.\install_windows.ps1
\`\`\`

## 🔧 Configuration Manuelle des Agents

Si les scripts automatiques ne fonctionnent pas:

### Configuration Linux Manuelle
1. Créer le répertoire: \`sudo mkdir -p /opt/supervision-agent\`
2. Configurer: 
   \`\`\`
   BACKEND_URL=http://$LOCAL_IP:8001/api
   AGENT_TOKEN=supervision-agent-token-2024
   SERVER_NAME=\$(hostname)
   \`\`\`

### Configuration Windows Manuelle
1. Créer le répertoire: \`C:\Program Files\SupervisionAgent\`
2. Configuration JSON:
   \`\`\`json
   {
     "BackendUrl": "http://$LOCAL_IP:8001/api",
     "AgentToken": "supervision-agent-token-2024",
     "ServerName": "%COMPUTERNAME%"
   }
   \`\`\`

## 🔍 Analyse des Logs

### Analyse Locale (Sans Internet)
- ✅ **Détection automatique** des problèmes de sécurité
- ✅ **Analyse de performance** basée sur des règles
- ✅ **Recommandations prédéfinies** pour chaque type de problème
- ✅ **Rapports PDF** générés localement

### Types d'Analyses Disponibles
1. **Sécurité**: Détection d'intrusions, échecs d'authentification
2. **Performance**: Problèmes mémoire, CPU, disque
3. **Système**: Pannes de services, erreurs critiques
4. **Générale**: Analyse complète de tous les aspects

## 🛠️ Dépannage

### Vérifier la Connectivité
\`\`\`bash
# Tester l'API backend
curl http://$LOCAL_IP:8001/api/

# Tester l'interface web
curl http://$LOCAL_IP:3000
\`\`\`

### Logs de Débogage
- Backend: \`tail -f /var/log/supervisor/backend.*.log\`
- Frontend: Logs dans la console navigateur
- Agents: \`journalctl -u supervision-agent.service -f\` (Linux)

## 🔐 Sécurité Réseau Local

1. **Firewall**: Ouvrir les ports 3000 et 8001
2. **Token**: Utiliser un token personnalisé pour les agents
3. **Accès**: Restreindre l'accès aux IP du réseau local

## 📊 Fonctionnalités Disponibles

✅ **Dashboard temps réel** avec statistiques
✅ **Gestion des serveurs** (ajout/suppression)
✅ **Analyse locale** des logs système
✅ **Rapports PDF** détaillés
✅ **Agents multi-plateforme** (Linux/Windows)
✅ **Interface sombre professionnelle**
✅ **Identification des serveurs impactés**

❌ **Non disponible sans internet**:
- Analyse IA externe (remplacée par analyse locale)
- Intégration ChatGPT (remplacée par guides locaux)
EOF

echo "✅ Guide d'installation créé: /app/INSTALLATION_RESEAU_LOCAL.md"

# 5. Créer un script de test de connectivité
echo ""
echo "🔍 Création du script de test..."
cat > /app/scripts/test_local_network.sh << 'EOF'
#!/bin/bash

echo "🧪 Test de Connectivité - Plateforme de Supervision Intelligente"
echo "=============================================================="

# Lire l'IP depuis la config
BACKEND_URL=$(grep REACT_APP_BACKEND_URL /app/frontend/.env | cut -d'=' -f2)
echo "📡 URL Backend configurée: $BACKEND_URL"

# Test API Backend
echo ""
echo "🔧 Test API Backend..."
if curl -s "$BACKEND_URL/api/" > /dev/null; then
    echo "✅ API Backend accessible"
else
    echo "❌ API Backend inaccessible"
fi

# Test Frontend
echo ""
echo "🎨 Test Frontend..."
FRONTEND_URL=${BACKEND_URL%:*}:3000
if curl -s "$FRONTEND_URL" > /dev/null; then
    echo "✅ Frontend accessible sur $FRONTEND_URL"
else
    echo "❌ Frontend inaccessible sur $FRONTEND_URL"
fi

# Test des services
echo ""
echo "⚙️ Statut des services:"
sudo supervisorctl status

echo ""
echo "🎯 Résumé:"
echo "- Interface web: $FRONTEND_URL"
echo "- API Backend: $BACKEND_URL/api"
echo "- Consultation du guide: cat /app/INSTALLATION_RESEAU_LOCAL.md"
EOF

chmod +x /app/scripts/test_local_network.sh
echo "✅ Script de test créé: /app/scripts/test_local_network.sh"

# 6. Redémarrer les services
echo ""
echo "🔄 Redémarrage des services..."
sudo supervisorctl restart all

echo ""
echo "🎉 Configuration terminée!"
echo ""
echo "📋 Prochaines étapes:"
echo "1. Testez la connectivité: ./scripts/test_local_network.sh"
echo "2. Accédez à l'interface: http://$LOCAL_IP:3000"
echo "3. Consultez le guide: cat INSTALLATION_RESEAU_LOCAL.md"
echo "4. Installez les agents sur vos serveurs à surveiller"
echo ""
echo "✅ La plateforme est maintenant configurée pour votre réseau local!"