# Déploiement GoAfrica Scraper sur Coolify

## 📋 Prérequis

1. **Serveur Coolify** configuré et accessible
2. **Domaine** pointant vers votre serveur (ex: `goafrica.votre-domaine.com`)
3. **Git repository** avec le code (GitHub, GitLab, etc.)

## 🚀 Étapes de déploiement

### 1. Préparer le repository Git

```bash
# Initialiser le repository si pas encore fait
git init
git add .
git commit -m "Initial commit - GoAfrica Scraper"

# Pousser vers votre repository GitHub
git remote add origin https://github.com/iastudio225/Gafrica-scrap.git
git push -u origin main
```

### 2. Créer l'application dans Coolify

1. **Connectez-vous** à votre interface Coolify
2. **Créer une nouvelle application** :
   - Type : `Docker Compose`
   - Source : Votre repository Git
   - Branch : `main`

### 3. Configuration de l'application

#### Variables d'environnement à définir :

```env
# Application
FLASK_ENV=production
PYTHONUNBUFFERED=1
PORT=5000

# Email (optionnel - pour les rapports automatiques)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=votre-email@gmail.com
SMTP_PASSWORD=votre-mot-de-passe-app
EMAIL_TO=destinataire@example.com
```

#### Domaine personnalisé :
- **Domaine** : `goafrica.votre-domaine.com`
- **HTTPS** : Activé (Let's Encrypt automatique)

### 4. Volumes persistants

Coolify créera automatiquement les volumes pour :
- `./goafrica_data` → Données extraites (CSV, catalogue, etc.)
- `./logs` → Logs de l'application

### 5. Déploiement

1. **Cliquez sur "Deploy"** dans Coolify
2. **Surveillez les logs** de build et déploiement
3. **Testez l'accès** : `https://goafrica.votre-domaine.com`

## 🔧 Configuration post-déploiement

### 1. Premier accès
- Accédez à votre application via le domaine configuré
- L'interface devrait s'afficher avec le message "Catalogue absent"

### 2. Construction du catalogue
- Allez dans **Configuration**
- Cliquez sur **"Construire le catalogue"** (peut prendre 10-15 minutes)
- Le catalogue sera sauvegardé dans le volume persistant

### 3. Test d'extraction
- Sélectionnez quelques sous-catégories
- Limitez à 1-2 pages pour un test rapide
- Lancez l'extraction pour vérifier le bon fonctionnement

## 📊 Monitoring et maintenance

### Logs de l'application
```bash
# Via Coolify interface ou CLI
coolify logs goafrica-scraper
```

### Sauvegarde des données
Les données sont automatiquement persistées dans les volumes Coolify :
- **Catalogue** : `goafrica_data/catalogue.json`
- **CSV extraits** : `goafrica_data/*.csv`
- **Configuration** : `goafrica_data/settings.json`

### Mise à jour de l'application
1. **Pousser les modifications** vers Git
2. **Redéployer** via Coolify (automatique si webhook configuré)

## 🔒 Sécurité

### Recommandations :
1. **Authentification** : Ajoutez un reverse proxy avec auth si nécessaire
2. **Rate limiting** : L'application a déjà des protections intégrées
3. **Monitoring** : Surveillez l'utilisation CPU/RAM via Coolify
4. **Backups** : Sauvegardez régulièrement le dossier `goafrica_data`

## 🚨 Dépannage

### Problèmes courants :

#### Application ne démarre pas
- Vérifiez les logs de build
- Assurez-vous que le port 5000 est bien exposé
- Vérifiez les variables d'environnement

#### Extraction lente/bloquée
- L'application a des protections anti-blocage intégrées
- Réduisez le nombre de threads si nécessaire
- Vérifiez les logs pour les erreurs de réseau

#### Données perdues
- Vérifiez que les volumes sont bien montés
- Les données sont dans `/app/goafrica_data` dans le container

## 📈 Optimisations

### Performance :
- **CPU** : 2 vCPU minimum recommandé
- **RAM** : 2 GB minimum (4 GB pour gros volumes)
- **Stockage** : SSD recommandé pour les I/O

### Scaling :
- L'application peut traiter plusieurs extractions simultanées
- Augmentez les ressources selon vos besoins de volume

## 🎯 Utilisation en production

Une fois déployé, votre GoAfrica Scraper sera accessible 24/7 avec :
- ✅ **Interface web moderne** pour la configuration
- ✅ **Extractions automatisées** programmables
- ✅ **Rapports email** automatiques
- ✅ **API REST** pour intégrations externes
- ✅ **Données persistantes** sauvegardées automatiquement

Votre application est maintenant prête pour une utilisation professionnelle ! 🚀