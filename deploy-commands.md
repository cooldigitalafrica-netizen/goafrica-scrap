# 🚀 Commandes de déploiement rapide

## Repository GitHub
```
https://github.com/iastudio225/Gafrica-scrap.git
```

## 📋 Configuration Coolify - Copier/Coller

### 1. Informations de base
```
Type: Docker Compose
Source: GitHub
Repository: https://github.com/iastudio225/Gafrica-scrap.git
Branch: main
Build Pack: Docker Compose
```

### 2. Variables d'environnement (à copier dans Coolify)
```env
FLASK_ENV=production
PORT=5000
DEBUG=false
SECRET_KEY=changez-cette-cle-secrete-unique-pour-production-123456789
EMAIL_ENABLED=false
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
EMAIL_TO=
EMAIL_ATTACH_CSV=true
PAUSE_FICHE=1.5
PAUSE_LISTE=1.5
MAX_RETRIES=4
MAX_THREADS=3
CORS_ORIGINS=*
```

### 3. Configuration domaine
```
Domaine: goafrica.votre-domaine.com
Port: 5000
HTTPS: Activé
```

## ⚡ Déploiement en 5 étapes

### Étape 1: Créer l'application
- Coolify → Nouveau projet → Ajouter ressource → Application

### Étape 2: Configuration source
- Type: `Docker Compose`
- Repository: `https://github.com/iastudio225/Gafrica-scrap.git`
- Branch: `main`

### Étape 3: Variables d'environnement
- Copier/coller les variables ci-dessus
- Modifier `SECRET_KEY` avec une clé unique
- Configurer email si souhaité

### Étape 4: Domaine
- Ajouter votre domaine
- Activer HTTPS

### Étape 5: Deploy
- Cliquer "Deploy"
- Attendre 2-3 minutes
- Tester l'accès

## 🔧 Post-déploiement

### Test de fonctionnement
```bash
# Vérifier le statut
curl https://votre-domaine.com/api/status

# Réponse attendue
{
  "ok": true,
  "catalogue": false,  # Normal au premier démarrage
  "output_dir": "/app/goafrica_data"
}
```

### Construction du catalogue
1. Accéder à l'interface web
2. Aller dans "Configuration"
3. Cliquer "Construire le catalogue"
4. Attendre 10-15 minutes

### Premier test d'extraction
1. Sélectionner 2-3 sous-catégories
2. Limiter à 1 page
3. Lancer l'extraction
4. Vérifier les résultats

## 📧 Configuration email Gmail (optionnel)

### Générer un mot de passe d'application
1. Compte Google → Sécurité
2. Authentification à 2 facteurs (obligatoire)
3. Mots de passe des applications
4. Générer nouveau mot de passe

### Variables email
```env
EMAIL_ENABLED=true
SMTP_USER=votre-email@gmail.com
SMTP_PASSWORD=mot-de-passe-application-genere
EMAIL_TO=destinataire@example.com
```

## 🚨 Dépannage rapide

### Application ne démarre pas
```bash
# Vérifier les logs dans Coolify
# Vérifier que PORT=5000
# Vérifier les variables d'environnement
```

### Domaine inaccessible
```bash
# Vérifier DNS: dig votre-domaine.com
# Vérifier certificat SSL dans Coolify
# Attendre propagation DNS (jusqu'à 24h)
```

### Extraction bloquée
```env
# Réduire les threads
MAX_THREADS=2

# Augmenter les pauses
PAUSE_FICHE=2.0
PAUSE_LISTE=2.0
```

## 📊 Monitoring

### URLs importantes
```
Interface: https://votre-domaine.com
API Status: https://votre-domaine.com/api/status
API Catalogue: https://votre-domaine.com/api/catalogue
```

### Logs
- Via interface Coolify
- Ou commande: `coolify logs nom-app`

---

**✅ Déploiement terminé ! Votre GoAfrica Scraper est opérationnel.**