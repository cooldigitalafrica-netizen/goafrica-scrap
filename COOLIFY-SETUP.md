# 🚀 Déploiement GoAfrica Scraper sur Coolify

## Repository GitHub
**URL** : https://github.com/iastudio225/Gafrica-scrap.git

## 📋 Checklist de déploiement

### ✅ 1. Prérequis
- [ ] Serveur Coolify opérationnel
- [ ] Domaine configuré (ex: `goafrica.votre-domaine.com`)
- [ ] Accès au repository GitHub

### ✅ 2. Configuration Coolify

#### Créer une nouvelle application
1. **Se connecter** à l'interface Coolify
2. **Nouveau projet** ou utiliser un projet existant
3. **Ajouter une ressource** → **Application**

#### Configuration de base
- **Type** : `Docker Compose`
- **Source** : `GitHub`
- **Repository** : `https://github.com/iastudio225/Gafrica-scrap.git`
- **Branch** : `main`
- **Build Pack** : `Docker Compose`

### ✅ 3. Variables d'environnement

Copier ces variables dans Coolify :

```env
# === APPLICATION ===
FLASK_ENV=production
PORT=5000
DEBUG=false

# === SÉCURITÉ ===
SECRET_KEY=changez-cette-cle-secrete-unique-pour-production

# === EMAIL (Optionnel) ===
EMAIL_ENABLED=true
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=votre-email@gmail.com
SMTP_PASSWORD=votre-mot-de-passe-application
EMAIL_TO=destinataire@example.com
EMAIL_ATTACH_CSV=true

# === SCRAPING (Optionnel - valeurs par défaut) ===
PAUSE_FICHE=1.5
PAUSE_LISTE=1.5
MAX_RETRIES=4
MAX_THREADS=5

# === CORS (Optionnel) ===
CORS_ORIGINS=https://votre-domaine.com
```

### ✅ 4. Configuration du domaine

#### Domaine personnalisé
- **Domaine** : `goafrica.votre-domaine.com`
- **Port** : `5000`
- **HTTPS** : ✅ Activé (Let's Encrypt automatique)

#### DNS
Assurez-vous que votre domaine pointe vers l'IP de votre serveur Coolify :
```
A    goafrica    IP.DE.VOTRE.SERVEUR
```

### ✅ 5. Volumes persistants

Coolify créera automatiquement ces volumes :
- **`./goafrica_data`** → Données extraites (CSV, catalogue, settings)
- **`./logs`** → Logs de l'application

### ✅ 6. Déploiement

1. **Cliquer sur "Deploy"** dans Coolify
2. **Surveiller les logs** de build (peut prendre 2-3 minutes)
3. **Vérifier le statut** : Application "Running"
4. **Tester l'accès** : https://goafrica.votre-domaine.com

## 🔧 Configuration post-déploiement

### 1. Premier accès
- Accédez à votre domaine configuré
- Vous devriez voir l'interface GoAfrica Scraper
- Status : "Catalogue absent" (normal au premier démarrage)

### 2. Construction du catalogue
1. **Aller dans "Configuration"**
2. **Cliquer sur "Construire le catalogue"**
3. **Attendre 10-15 minutes** (découverte de toutes les catégories)
4. **Vérifier** : Le catalogue devrait maintenant être disponible

### 3. Test d'extraction
1. **Sélectionner** 2-3 sous-catégories
2. **Limiter à 1 page** pour un test rapide
3. **Lancer l'extraction**
4. **Vérifier** les résultats dans l'onglet "Résultats"

## 📊 Monitoring

### Logs de l'application
```bash
# Via interface Coolify
Aller dans votre application → Logs

# Ou via CLI Coolify
coolify logs votre-app-name
```

### Health Check
L'application expose un endpoint de santé :
```
GET https://goafrica.votre-domaine.com/api/status
```

Réponse attendue :
```json
{
  "ok": true,
  "catalogue": true,
  "output_dir": "/app/goafrica_data"
}
```

## 🚨 Dépannage

### Problème : Application ne démarre pas
**Solution** :
1. Vérifier les logs de build dans Coolify
2. S'assurer que le port 5000 est bien configuré
3. Vérifier les variables d'environnement

### Problème : Domaine inaccessible
**Solution** :
1. Vérifier la configuration DNS
2. Attendre la propagation DNS (jusqu'à 24h)
3. Vérifier les certificats SSL dans Coolify

### Problème : Extraction lente
**Solution** :
1. Réduire le nombre de threads (MAX_THREADS=2)
2. Augmenter les pauses (PAUSE_FICHE=2.0)
3. Vérifier les logs pour les erreurs de blocage

### Problème : Données perdues
**Solution** :
1. Vérifier que les volumes sont bien montés
2. Les données sont dans `/app/goafrica_data` dans le container
3. Sauvegarder régulièrement via l'interface Coolify

## 📈 Optimisation production

### Ressources recommandées
- **CPU** : 2 vCPU minimum
- **RAM** : 2-4 GB selon le volume d'extraction
- **Stockage** : 20 GB minimum (SSD recommandé)

### Configuration email Gmail
Pour utiliser Gmail avec l'application :

1. **Activer l'authentification à 2 facteurs** sur votre compte Gmail
2. **Générer un mot de passe d'application** :
   - Aller dans Paramètres Google → Sécurité
   - Mots de passe des applications
   - Générer un nouveau mot de passe
3. **Utiliser ce mot de passe** dans `SMTP_PASSWORD`

### Sauvegardes automatiques
Configurez des sauvegardes régulières du volume `goafrica_data` :
- Via Coolify (si disponible)
- Ou script cron personnalisé

## 🎯 Utilisation en production

Une fois déployé, votre GoAfrica Scraper offre :

- ✅ **Interface web 24/7** accessible via votre domaine
- ✅ **Extractions automatisées** programmables
- ✅ **Rapports email** avec statistiques
- ✅ **API REST** pour intégrations externes
- ✅ **Données persistantes** sauvegardées automatiquement
- ✅ **Monitoring** intégré avec logs

## 📞 Support

En cas de problème :
1. **Consulter les logs** dans Coolify
2. **Vérifier la documentation** dans le repository
3. **Créer une issue** sur GitHub si nécessaire

---

**🚀 Votre GoAfrica Scraper est maintenant prêt pour une utilisation professionnelle !**

Repository : https://github.com/iastudio225/Gafrica-scrap.git