# NAO-OS — Système Autonome de Prise de Décision par Intelligence Artificielle

> **Conception et Implémentation d'un Système de Décision Autonome basé sur les Large Language Models avec Pipeline de Feedback Humain-IA, Dashboard Web Multi-Utilisateurs et Évaluation Qualitative en Temps Réel**

---

## 🎯 Présentation

**NAO-OS** est un système d'orchestration décisionnelle autonome qui utilise l'intelligence artificielle (Google Gemini) pour analyser des situations, proposer des décisions structurées, et s'améliorer continuellement grâce à un mécanisme de feedback humain.

Le système dispose d'un **dashboard web complet** avec gestion multi-utilisateurs, accessible depuis n'importe quel navigateur.

---

## ⚙️ Architecture du Système

```
INPUT (question / situation)
        ↓
   run.py  ←  Point d'entrée principal
        ↓
 nao_clone.py  ←  Cerveau IA (Google Gemini)
        ↓
 decision_router.py  ←  Moteur de règles
        ↓
   ┌────────────────────────────────┐
   │  score ≥ 0.85  →  AUTO ✅     │  Exécution automatique
   │  score 0.60–0.85 → REVIEW 🔍  │  Validation humaine requise
   │  score < 0.60  →  ESCALATE 🚨 │  Arrêt + alerte urgente
   └────────────────────────────────┘
        ↓
 execution_layer.py  ←  Exécution de la décision
        ↓
 memory/  ←  Logs CSV + JSON + Métriques
        ↓
 quality_gate.py  ←  Évaluation qualité (Accuracy, Drift)
        ↓
 integrations/  ←  Notion / Telegram / OpenClaw
```

---

## 🗂️ Structure du Projet

```
nao-os/
│
├── core/
│   ├── nao_clone.py          # Cerveau IA — Gemini + moteur local intelligent
│   ├── decision_router.py    # Règles AUTO / REVIEW / ESCALATE
│   └── execution_layer.py    # Exécution des décisions
│
├── brain/
│   ├── axioms.md             # Règles métier (modifier sans toucher au code)
│   └── voice_examples.md     # Exemples de raisonnement pour l'IA
│
├── memory/
│   ├── decision_log.csv      # Historique complet des décisions
│   ├── state_memory.json     # État actuel du système
│   ├── metrics.csv           # Métriques de performance
│   ├── feedback_log.json     # Corrections humaines
│   ├── pending_review.json   # Décisions en attente
│   └── users.json            # Comptes utilisateurs (dashboard)
│
├── integrations/
│   ├── notion_adapter.py     # Envoi vers Notion
│   ├── telegram_adapter.py   # Alertes Telegram
│   └── openclaw_adapter.py   # Connexion OpenClaw
│
├── quality/
│   └── quality_gate.py       # Accuracy, Drift Score, Error Patterns
│
├── dashboard/
│   ├── server.py             # API REST Flask + Authentification
│   └── static/
│       ├── index.html        # Dashboard principal
│       ├── login.html        # Page de connexion
│       ├── style.css         # Design premium dark mode
│       └── app.js            # Logique frontend
│
├── config.py                 # Configuration centrale + .env
├── run.py                    # Orchestrateur CLI principal
├── test_cases.py             # Suite de 26 tests unitaires
├── requirements.txt          # Dépendances Python
├── .env.example              # Template de configuration
└── README.md                 # Documentation
```

---

## 🚀 Installation

### Prérequis
- Python 3.10+
- pip

### 1. Cloner le projet
```bash
git clone https://github.com/votre-username/nao-os.git
cd nao-os
```

### 2. Installer les dépendances
```bash
pip install -r requirements.txt
```

### 3. Configurer l'environnement
```bash
# Copier le template
copy .env.example .env   # Windows
cp .env.example .env     # Linux/Mac
```

Ouvrir `.env` et remplir :
```env
GEMINI_API_KEY=votre_cle_gemini_ici
GEMINI_MODEL=models/gemini-2.0-flash-lite
AUTO_THRESHOLD=0.85
REVIEW_THRESHOLD=0.60
```

> 💡 Obtenir une clé Gemini gratuite : [aistudio.google.com](https://aistudio.google.com)

---

## 🖥️ Dashboard Web (Interface Visuelle)

### Lancer le dashboard
```powershell
# Windows
$env:PYTHONUTF8=1; python dashboard/server.py
```

```bash
# Linux/Mac
PYTHONUTF8=1 python dashboard/server.py
```

### Accéder au dashboard
Ouvrir le navigateur sur : **http://localhost:5000**

### Comptes par défaut

| Compte | Mot de passe | Rôle |
|--------|-------------|------|
| `admin` | `admin123` | Administrateur |
| `user1` | `user123` | Utilisateur |

### Fonctionnalités du Dashboard

| Onglet | Description |
|--------|-------------|
| **Dashboard** | Stats globales, pipeline animé, décisions récentes |
| **Décider** | Soumettre une question à NAO en temps réel |
| **Historique** | Toutes les décisions avec recherche et filtres |
| **Feedback** | Valider ou corriger les décisions (learning loop) |
| **Métriques** | Accuracy, drift score, patterns d'erreurs |
| **Utilisateurs** | Gérer les comptes (admin uniquement) |

---

## 👥 Mode Multi-Utilisateurs

Le système supporte plusieurs utilisateurs avec des rôles distincts.

### Rôles

| Rôle | Permissions |
|------|-------------|
| **admin** | Accès complet + gestion des utilisateurs |
| **user** | Décisions, historique personnel, feedback |

### Gestion des utilisateurs (via dashboard)
1. Se connecter en tant qu'admin
2. Aller dans l'onglet **Utilisateurs**
3. Créer / supprimer des comptes

### Gestion via API REST
```bash
# Créer un utilisateur
POST /api/admin/users
{ "username": "marie", "password": "pass123", "name": "Marie Dupont", "role": "user" }

# Supprimer un utilisateur
DELETE /api/admin/users/marie

# Changer le mot de passe
PUT /api/admin/users/marie/password
{ "password": "newpass456" }
```

---

## ▶️ Utilisation — Mode CLI

> **Windows PowerShell** : préfixer chaque commande avec `$env:PYTHONUTF8=1;`

### Lancer une décision
```powershell
$env:PYTHONUTF8=1; python run.py "Doit-on signer le contrat avec le client X ?"
```

### Mode interactif
```powershell
$env:PYTHONUTF8=1; python run.py --interactive
```
```
NAO > Doit-on recruter ce candidat ?
NAO > Approuver le budget de 50 000 euros ?
NAO > report        ← voir les métriques
NAO > feedback      ← corriger une décision
NAO > exit
```

### Toutes les commandes CLI
```powershell
# Question directe
$env:PYTHONUTF8=1; python run.py "ta question"

# Mode interactif
$env:PYTHONUTF8=1; python run.py --interactive

# Rapport qualité
$env:PYTHONUTF8=1; python run.py --report

# Corriger une décision (learning loop)
$env:PYTHONUTF8=1; python run.py --feedback

# État du système
$env:PYTHONUTF8=1; python run.py --state

# Tests unitaires (26 tests)
$env:PYTHONUTF8=1; python test_cases.py
```

---

## 🌐 API REST

Le dashboard expose une API REST complète.

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `POST` | `/api/auth/login` | Connexion |
| `POST` | `/api/auth/logout` | Déconnexion |
| `GET` | `/api/auth/me` | Utilisateur courant |
| `POST` | `/api/decide` | Lancer une décision |
| `GET` | `/api/decisions` | Historique des décisions |
| `GET` | `/api/metrics` | Métriques qualité |
| `GET` | `/api/state` | État du système |
| `POST` | `/api/feedback` | Enregistrer un feedback |
| `GET` | `/api/admin/users` | Liste des utilisateurs |
| `POST` | `/api/admin/users` | Créer un utilisateur |
| `DELETE` | `/api/admin/users/<u>` | Supprimer un utilisateur |

### Exemple d'appel API
```bash
# Lancer une décision
curl -X POST http://localhost:5000/api/decide \
  -H "Content-Type: application/json" \
  -d '{"input": "Doit-on signer le contrat ?"}'
```

```json
{
  "decision": "Procéder à la signature après révision juridique...",
  "confidence": 0.76,
  "risk_level": "MEDIUM",
  "routing": "REVIEW",
  "status": "PENDING_REVIEW"
}
```

---

## 🧪 Exemples de Décisions

| Question | Décision NAO | Route |
|---|---|---|
| `"Signer contrat 15 000€ ?"` | Révision juridique avant signature | 🔍 REVIEW |
| `"Recruter candidat senior ?"` | 2 entretiens techniques + 1 RH | 🔍 REVIEW |
| `"Renouveler abonnement client ?"` | Audit KPIs avant renouvellement | ✅ AUTO |
| `"Investir 80 000€ ?"` | Validation COMEX obligatoire | 🚨 ESCALATE |
| `"Résilier contrat immédiatement ?"` | STOP — consulter juridique | 🚨 ESCALATE |
| `"Onboarding nouveau client ?"` | Assigner account manager sous 48h | ✅ AUTO |
| `"Lancer produit en production ?"` | Tests QA + staging d'abord | 🔍 REVIEW |
| `"Partenariat avec startup TechX ?"` | Due diligence requise | 🔍 REVIEW |

---

## 🧠 Learning Layer — Boucle d'Apprentissage Continu

| Étape | Action |
|-------|--------|
| 1 | NAO analyse et propose une décision |
| 2 | La décision est sauvegardée dans `decision_log.csv` |
| 3 | L'humain valide ou corrige via Dashboard ou `--feedback` |
| 4 | `quality_gate.py` compare IA vs humain |
| 5 | `metrics.csv` est mis à jour (accuracy, drift) |
| 6 | Le développeur améliore `axioms.md` |
| 7 | NAO décide mieux la prochaine fois |

---

## 📊 Quality Gate — Métriques

| Métrique | Description |
|---|---|
| **Accuracy** | % décisions acceptées sans correction |
| **Avg Confidence** | Confiance moyenne du système |
| **Drift Score** | Stabilité sur les 10 dernières décisions |
| **Error Patterns** | Types d'erreurs les plus fréquents |

---

## 🛠️ Améliorer NAO sans toucher au code

### 1. Modifier les règles métier
Éditer `brain/axioms.md` :
```markdown
## RÈGLE AJOUTÉE
- Tout contrat > 10 000€ → confidence max 0.75 → toujours REVIEW
- Tout nouveau client sans historique → réduire confidence de 0.20
```

### 2. Ajouter des exemples
Éditer `brain/voice_examples.md` :
```markdown
## EXEMPLE RÉEL
INPUT: "Approuver remise de 30% pour client fidèle ?"
RÉPONSE: { "decision": "Accorder 15% max...", "confidence": 0.74, ... }
```

### 3. Ajuster les seuils dans `.env`
```env
AUTO_THRESHOLD=0.90    # Plus strict pour auto-exécution
REVIEW_THRESHOLD=0.65  # Plus de décisions en review
```

---

## 🔌 Intégrations (optionnelles)

| Intégration | Variables `.env` | Rôle |
|---|---|---|
| **Notion** | `NOTION_TOKEN` + `NOTION_DATABASE_ID` | Push décisions |
| **Telegram** | `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` | Alertes mobile |
| **OpenClaw** | `OPENCLAW_API_URL` | Orchestration externe |

---

## 🧰 Technologies Utilisées

| Technologie | Usage |
|---|---|
| **Python 3.10+** | Langage principal |
| **Google Gemini AI** | Moteur de décision IA |
| **Flask + Flask-CORS** | API REST + Dashboard web |
| **HTML / CSS / JavaScript** | Interface utilisateur (Vanilla) |
| **CSV / JSON** | Stockage mémoire (sans base de données) |
| **python-dotenv** | Variables d'environnement |
| **unittest** | 26 tests automatisés |

---

## 📈 Roadmap

- [x] Pipeline de décision complet (run → route → execute → log)
- [x] Moteur local intelligent (16 catégories de décisions)
- [x] Boucle de feedback humain
- [x] Quality Gate avec métriques
- [x] 26 tests unitaires
- [x] Intégrations Notion / Telegram / OpenClaw (stubs)
- [x] Dashboard Web (Flask + HTML/CSS/JS)
- [x] Mode multi-utilisateurs avec rôles admin/user
- [x] API REST complète
- [ ] Export rapport PDF
- [ ] Déploiement cloud (Heroku / Railway)

---

## 👨‍💻 Auteur

Projet réalisé dans le cadre du **Projet de Fin d'Études (PFE)**.

> *"NAO-OS transforme les décisions informelles et non-tracées en un système intelligent, cohérent et auto-apprenant."*

---

## 📄 Licence

MIT License — libre d'utilisation et de modification.
