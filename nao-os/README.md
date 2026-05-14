# NAO-OS — Autonomous AI Decision Orchestration System

> **Design and Implementation of an Autonomous Decision System based on Large Language Models with Human-AI Feedback Pipeline, Multi-User Web Dashboard and Real-Time Quality Evaluation**

---

## 🎯 Overview

**NAO-OS** is an autonomous decision orchestration system that uses AI (Google Gemini) to analyze situations, propose structured decisions, and continuously improve through a human feedback mechanism.

The system includes a **full web dashboard** with multi-user management, accessible from any browser.

---

## ⚙️ System Architecture

```
INPUT (question / situation)
        ↓
   run.py  ←  Main entry point
        ↓
 nao_clone.py  ←  AI Brain (Google Gemini)
        ↓
 decision_router.py  ←  Rules engine
        ↓
   ┌──────────────────────────────────┐
   │  score ≥ 0.85  →  AUTO ✅       │  Auto-executed
   │  score 0.60–0.85 → REVIEW 🔍   │  Human validation required
   │  score < 0.60  →  ESCALATE 🚨  │  Stop + urgent alert
   └──────────────────────────────────┘
        ↓
 execution_layer.py  ←  Decision execution
        ↓
 memory/  ←  CSV Logs + JSON + Metrics
        ↓
 quality_gate.py  ←  Quality evaluation (Accuracy, Drift)
        ↓
 integrations/  ←  Notion / Telegram / OpenClaw
```

---

## 🗂️ Project Structure

```
nao-os/
│
├── core/
│   ├── nao_clone.py          # AI Brain — Gemini + smart local engine
│   ├── decision_router.py    # Routing rules AUTO / REVIEW / ESCALATE
│   └── execution_layer.py    # Decision execution
│
├── brain/
│   ├── axioms.md             # Business rules (edit without touching code)
│   └── voice_examples.md     # AI reasoning examples
│
├── memory/
│   ├── decision_log.csv      # Full decision history
│   ├── state_memory.json     # Current system state
│   ├── metrics.csv           # Performance metrics
│   ├── feedback_log.json     # Human corrections
│   ├── pending_review.json   # Decisions awaiting review
│   └── users.json            # Dashboard user accounts
│
├── integrations/
│   ├── notion_adapter.py     # Push to Notion
│   ├── telegram_adapter.py   # Telegram alerts
│   └── openclaw_adapter.py   # OpenClaw connection
│
├── quality/
│   └── quality_gate.py       # Accuracy, Drift Score, Error Patterns
│
├── dashboard/
│   ├── server.py             # Flask REST API + Authentication
│   └── static/
│       ├── index.html        # Main dashboard
│       ├── login.html        # Login page
│       ├── style.css         # Premium dark mode design
│       └── app.js            # Frontend logic
│
├── config.py                 # Central config + .env loader
├── run.py                    # CLI orchestrator
├── test_cases.py             # 26 unit tests
├── requirements.txt          # Python dependencies
├── .env.example              # Configuration template
└── README.md                 # Documentation
```

---

## 🚀 Installation

### Prerequisites
- Python 3.10+
- pip

### 1. Clone the project
```bash
git clone https://github.com/your-username/nao-os.git
cd nao-os
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure environment
```bash
# Windows
copy .env.example .env

# Linux/Mac
cp .env.example .env
```

Edit `.env` and fill in:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=models/gemini-2.0-flash-lite
AUTO_THRESHOLD=0.85
REVIEW_THRESHOLD=0.60
```

> 💡 Get a free Gemini API key at: [aistudio.google.com](https://aistudio.google.com)

---

## 🖥️ Web Dashboard

### Start the dashboard
```powershell
# Windows
$env:PYTHONUTF8=1; python dashboard/server.py

# Linux/Mac
PYTHONUTF8=1 python dashboard/server.py
```

### Access the dashboard
Open your browser at: **http://localhost:5000**

### Default accounts

| Account | Password | Role |
|---------|----------|------|
| `admin` | `admin123` | Administrator |
| `user1` | `user123` | Standard user |

### Dashboard Features

| Tab | Description |
|-----|-------------|
| **Dashboard** | Global stats, animated pipeline, recent decisions |
| **Decide** | Submit a question to NAO in real time |
| **History** | All decisions with search and filters |
| **Feedback** | Validate or correct decisions (learning loop) |
| **Metrics** | Accuracy, drift score, error patterns |
| **Users** | Manage accounts (admin only) |

---

## 👥 Multi-User Mode

The system supports multiple users with distinct roles.

### Roles

| Role | Permissions |
|------|------------|
| **admin** | Full access + user management |
| **user** | Decisions, personal history, feedback |

### User Management (via dashboard)
1. Log in as admin
2. Go to the **Users** tab
3. Create / delete accounts

### User Management via REST API
```bash
# Create a user
POST /api/admin/users
{ "username": "john", "password": "pass123", "name": "John Doe", "role": "user" }

# Delete a user
DELETE /api/admin/users/john

# Change password
PUT /api/admin/users/john/password
{ "password": "newpass456" }
```

---

## ▶️ CLI Usage

> **Windows PowerShell**: prefix each command with `$env:PYTHONUTF8=1;`

### Run a decision
```powershell
$env:PYTHONUTF8=1; python run.py "Should we sign the contract with client X?"
```

### Interactive mode
```powershell
$env:PYTHONUTF8=1; python run.py --interactive
```
```
NAO > Should we hire this candidate?
NAO > Approve a budget of $50,000?
NAO > report        ← view quality metrics
NAO > feedback      ← correct a decision
NAO > exit
```

### All CLI commands
```powershell
# Direct question
$env:PYTHONUTF8=1; python run.py "your question here"

# Interactive mode
$env:PYTHONUTF8=1; python run.py --interactive

# Quality report
$env:PYTHONUTF8=1; python run.py --report

# Human feedback (learning loop)
$env:PYTHONUTF8=1; python run.py --feedback

# System state
$env:PYTHONUTF8=1; python run.py --state

# Run all tests (26 tests)
$env:PYTHONUTF8=1; python test_cases.py
```

---

## 🌐 REST API

The dashboard exposes a complete REST API.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/auth/login` | Login |
| `POST` | `/api/auth/logout` | Logout |
| `GET` | `/api/auth/me` | Current user |
| `POST` | `/api/decide` | Run a decision |
| `GET` | `/api/decisions` | Decision history |
| `GET` | `/api/metrics` | Quality metrics |
| `GET` | `/api/state` | System state |
| `POST` | `/api/feedback` | Submit feedback |
| `GET` | `/api/admin/users` | List all users |
| `POST` | `/api/admin/users` | Create a user |
| `DELETE` | `/api/admin/users/<u>` | Delete a user |

### API Example
```bash
# Run a decision
curl -X POST http://localhost:5000/api/decide \
  -H "Content-Type: application/json" \
  -d '{"input": "Should we sign this contract?"}'
```

```json
{
  "decision": "Proceed with signing after legal review of key clauses...",
  "confidence": 0.76,
  "risk_level": "MEDIUM",
  "routing": "REVIEW",
  "status": "PENDING_REVIEW"
}
```

---

## 🧪 Decision Examples

| Question | NAO Decision | Route |
|---|---|---|
| `"Sign contract for $15,000?"` | Legal review before signing | 🔍 REVIEW |
| `"Hire senior developer?"` | 2 tech interviews + 1 HR | 🔍 REVIEW |
| `"Renew client subscription?"` | KPI audit before renewal | ✅ AUTO |
| `"Invest $80,000?"` | Executive committee approval required | 🚨 ESCALATE |
| `"Terminate contract immediately?"` | STOP — consult legal team | 🚨 ESCALATE |
| `"Onboard new premium client?"` | Assign account manager within 48h | ✅ AUTO |
| `"Launch product to production?"` | QA tests + staging first | 🔍 REVIEW |
| `"Strategic partnership with TechX?"` | Due diligence required | 🔍 REVIEW |

---

## 🧠 Learning Layer — Continuous Feedback Loop

| Step | Action |
|------|--------|
| 1 | NAO analyzes and proposes a decision |
| 2 | Decision is saved to `decision_log.csv` |
| 3 | Human validates or corrects via Dashboard or `--feedback` |
| 4 | `quality_gate.py` compares AI vs human |
| 5 | `metrics.csv` is updated (accuracy, drift) |
| 6 | Developer improves `axioms.md` |
| 7 | NAO makes better decisions next time |

---

## 📊 Quality Gate — Metrics

| Metric | Description |
|--------|-------------|
| **Accuracy** | % decisions accepted without correction |
| **Avg Confidence** | System average confidence score |
| **Drift Score** | Stability over last 10 decisions |
| **Error Patterns** | Most frequent error types |

---

## 🛠️ Improve NAO Without Touching Code

### 1. Edit business rules
Edit `brain/axioms.md`:
```markdown
## NEW RULE
- Any contract > $10,000 → max confidence 0.75 → always REVIEW
- Any new client without history → reduce confidence by 0.20
```

### 2. Add examples
Edit `brain/voice_examples.md`:
```markdown
## REAL EXAMPLE
INPUT: "Approve 30% discount for loyal client?"
RESPONSE: { "decision": "Grant 15% max...", "confidence": 0.74, ... }
```

### 3. Adjust thresholds in `.env`
```env
AUTO_THRESHOLD=0.90    # Stricter auto-execution
REVIEW_THRESHOLD=0.65  # More decisions go to review
```

---

## 🔌 Optional Integrations

| Integration | `.env` Variables | Role |
|---|---|---|
| **Notion** | `NOTION_TOKEN` + `NOTION_DATABASE_ID` | Push decisions |
| **Telegram** | `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` | Mobile alerts |
| **OpenClaw** | `OPENCLAW_API_URL` | External orchestration |

---

## 🧰 Tech Stack

| Technology | Usage |
|---|---|
| **Python 3.10+** | Main language |
| **Google Gemini AI** | AI decision engine |
| **Flask + Flask-CORS** | REST API + Web dashboard |
| **HTML / CSS / JavaScript** | Frontend UI (Vanilla) |
| **CSV / JSON** | Memory storage (no database) |
| **python-dotenv** | Environment variables |
| **unittest** | 26 automated tests |

---

## 📈 Roadmap

- [x] Complete decision pipeline (run → route → execute → log)
- [x] Smart local engine (16 decision categories)
- [x] Human feedback loop
- [x] Quality Gate with metrics
- [x] 26 unit tests
- [x] Notion / Telegram / OpenClaw integrations (stubs)
- [x] Web Dashboard (Flask + HTML/CSS/JS)
- [x] Multi-user mode with admin/user roles
- [x] Complete REST API
- [ ] PDF report export
- [ ] Cloud deployment (Railway / Heroku)

---

## 👨‍💻 Author

Final Year Project (PFE) — Computer Science.

> *"NAO-OS transforms informal, untracked decisions into an intelligent, consistent and self-improving system."*

---

## 📄 License

MIT License — free to use and modify.
