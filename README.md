# 🛡️ Plateforme de Supervision Intelligente

Une plateforme complète de supervision de serveurs alimentée par l'IA, utilisant Claude Sonnet 4 pour l'analyse intelligente des logs et la génération de recommandations avec intégration ChatGPT pour l'implémentation step-by-step.

## 🌟 Fonctionnalités

### 🎯 Fonctionnalités Principales
- **Dashboard en temps réel** avec statistiques système
- **Gestion des serveurs** - Ajout, configuration et monitoring
- **Agents de monitoring** automatiques (Linux/Windows)
- **Analyse IA avancée** avec Claude Sonnet 4
- **Génération de rapports** HTML complets
- **Interface sombre professionnelle** optimisée pour les ops teams

### 🤖 Analyse IA Intelligente
- **Analyse de sécurité** - Détection de menaces et vulnérabilités
- **Analyse de performance** - Optimisation des ressources
- **Troubleshooting** - Diagnostic automatique des problèmes
- **Recommandations IA actionables** pour chaque problème détecté
- **🆕 Intégration ChatGPT** - Bouton "Appliquer avec ChatGPT" pour chaque analyse générale
- **🆕 Guides step-by-step** - Plans d'action détaillés avec commandes exactes
- **🆕 Rapports PDF** - Génération automatique de rapports professionnels

### 📊 Monitoring Complet
- Métriques système (CPU, RAM, Disque, Réseau)
- Collecte automatique des logs système
- Alertes en temps réel
- Historique des analyses

## 🚀 Installation des Agents

### Agent Linux
```bash
# Script disponible dans /app/backend/agents/install_agent_linux.sh
sudo ./install_agent_linux.sh
```

### Agent Windows
```powershell
# Script disponible dans /app/backend/agents/install_agent_windows.ps1
.\install_agent_windows.ps1
```

## 🔧 Technologies Utilisées

### Backend
- **FastAPI** - API REST moderne et performante
- **MongoDB** - Base de données NoSQL pour la scalabilité
- **Claude Sonnet 4** - IA pour l'analyse intelligente des logs
- **Emergent LLM Key** - Intégration IA simplifiée

### Frontend
- **React** - Interface utilisateur moderne
- **Shadcn/UI** - Composants UI professionnels
- **Tailwind CSS** - Styling responsive et moderne
- **Lucide React** - Icônes professionnelles

## 📋 API Endpoints Principaux

- `GET /api/stats` - Statistiques système
- `GET /api/servers` - Liste des serveurs
- `POST /api/servers` - Ajouter un serveur
- `POST /api/analysis/logs` - Analyse IA des logs
- `GET /api/scan` - Scan complet du système
- `GET /api/report` - Génération de rapport HTML

## 🎨 Interface

L'interface utilise un **design sombre professionnel** avec :
- Dashboard temps réel avec métriques essentielles
- Gestion visuelle des serveurs avec statuts colorés  
- Analyses IA avec niveaux de sévérité et Recommandations IA
- Navigation intuitive entre dashboard, serveurs et analyses
- **🆕 Boutons ChatGPT intégrés** pour chaque analyse générale
- **🆕 Génération de rapports PDF** avec design professionnel
- **🆕 Ouverture automatique** de ChatGPT avec prompt structuré
