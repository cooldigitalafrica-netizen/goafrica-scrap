# 🌍 GoAfrica Scraper

Application web complète pour l'extraction et l'analyse de données d'entreprises africaines depuis GoAfrica Online.

## ✨ Fonctionnalités

- **🔍 Extraction intelligente** : 32 catégories, 500+ sous-catégories, 40+ pays africains
- **🎯 Interface moderne** : Dashboard, monitoring temps réel, visualisations
- **⚡ Multi-threading** : Jusqu'à 5 threads parallèles pour des extractions rapides
- **📊 Enrichissement** : Validation téléphones + géocodage GPS automatique
- **📧 Rapports automatiques** : Emails avec statistiques et fichiers CSV
- **⏰ Planification** : Extractions programmées automatiques
- **🔒 Anti-blocage** : Rotation User-Agents, pauses intelligentes

## 🚀 Déploiement rapide sur Coolify

### 1. Prérequis
- Serveur avec Coolify installé
- Domaine configuré (ex: `goafrica.votre-domaine.com`)
- Repository Git

### 2. Configuration Coolify

```bash
# Cloner ce repository
git clone https://github.com/cooldigitalafrica-netizen/goafrica-scrap.git
cd goafrica-scrap

# Pousser vers votre Git (si vous avez fait des modifications locales)
git add .
git commit -m "Préparation déploiement Coolify"
git push
```

### 3. Variables d'environnement

Dans Coolify, configurez ces variables :

```env
FLASK_ENV=production
PORT=5000
SMTP_USER=votre-email@gmail.com
SMTP_PASSWORD=votre-mot-de-passe-app
EMAIL_TO=destinataire@example.com
SECRET_KEY=votre-cle-secrete-unique
```

### 4. Déploiement

1. **Créer une nouvelle application** dans Coolify
2. **Type** : Docker Compose
3. **Source** : Votre repository Git
4. **Domaine** : `goafrica.votre-domaine.com`
5. **Deploy** 🚀

## 📋 Utilisation

### Premier démarrage
1. Accédez à votre domaine
2. **Configuration** → Construire le catalogue (15 min)
3. Sélectionnez vos sous-catégories
4. Lancez votre première extraction !

### Extraction typique
- **Sélection** : Choisissez catégories/pays
- **Configuration** : Threads, pages max, enrichissement
- **Monitoring** : Suivi temps réel avec logs
- **Résultats** : Export CSV/Excel automatique

## 📊 Données extraites

Pour chaque entreprise :
- **Identification** : Nom, catégorie, sous-catégorie
- **Contact** : 3 téléphones, site web, email
- **Localisation** : Pays, ville, adresse complète
- **Qualité** : Note/5, avis, statut Premium
- **Enrichissement** : Téléphones validés, coordonnées GPS

## 🔧 Configuration avancée

### Variables d'environnement complètes

Voir `.env.example` pour toutes les options disponibles.

### Volumes persistants

- `./goafrica_data` : Données extraites, catalogue, configuration
- `./logs` : Logs de l'application

### API REST

L'application expose une API complète :

```bash
# Statut
GET /api/status

# Catalogue
GET /api/catalogue
POST /api/catalogue/build

# Extraction
POST /api/extract
GET /api/jobs/{job_id}
DELETE /api/jobs/{job_id}

# Données
GET /api/stats
GET /api/search
GET /api/files
```

## 📈 Performance

### Recommandations serveur
- **CPU** : 2 vCPU minimum
- **RAM** : 2-4 GB selon volume
- **Stockage** : SSD recommandé
- **Réseau** : Bande passante stable

### Optimisations
- **Threads** : 2-3 recommandés (évite le blocage)
- **Pauses** : Configurables via variables d'env
- **Reprise** : Système de progression automatique

## 🛡️ Sécurité

- **Rate limiting** intégré
- **User-Agent rotation** automatique
- **Détection de blocage** avec pauses adaptatives
- **Variables d'environnement** pour les secrets
- **CORS** configurable

## 📚 Documentation

- **[Guide de déploiement Coolify](coolify-deploy.md)** : Instructions détaillées
- **[Configuration](env.example)** : Toutes les variables disponibles
- **API** : Documentation intégrée dans l'interface

## 🤝 Support

- **Issues** : Utilisez GitHub Issues
- **Documentation** : Consultez les fichiers `.md`
- **Logs** : Accessibles via Coolify ou `/logs`

## 📄 Licence

MIT License - Voir [LICENSE](LICENSE) pour plus de détails.

---

**🚀 Prêt à extraire des milliers d'entreprises africaines ?**

Déployez maintenant sur Coolify et commencez vos extractions en quelques minutes !