"""
NAO-OS Configuration — v3 (Tiered Routing)
"""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR    = Path(__file__).parent
BRAIN_DIR   = ROOT_DIR / "brain"
MEMORY_DIR  = ROOT_DIR / "memory"

AXIOMS_PATH         = BRAIN_DIR / "axioms.md"
VOICE_EXAMPLES_PATH = BRAIN_DIR / "voice_examples.md"
DECISION_LOG_PATH   = MEMORY_DIR / "decision_log.csv"
STATE_MEMORY_PATH   = MEMORY_DIR / "state_memory.json"
METRICS_PATH        = MEMORY_DIR / "metrics.csv"
CPA_LOG_PATH        = MEMORY_DIR / "cpa_log.json"
TIER_STATE_PATH     = MEMORY_DIR / "tier_state.json"

load_dotenv(ROOT_DIR / ".env")

GEMINI_API_KEY  = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL    = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

NOTION_TOKEN       = os.getenv("NOTION_TOKEN", "")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID", "")
OPENCLAW_API_URL   = os.getenv("OPENCLAW_API_URL", "")

# ── Tiered Routing Thresholds ─────────────────────────────────────────────────
TIER1_THRESHOLD    = float(os.getenv("TIER1_THRESHOLD", "0.85"))   # AUTO-EXECUTE
TIER2_MIN          = float(os.getenv("TIER2_MIN",       "0.65"))   # REVIEW (was 0.60)
# Below TIER2_MIN → TIER-3 ESCALATE

# Legacy aliases (used in older modules)
AUTO_THRESHOLD     = TIER1_THRESHOLD
REVIEW_THRESHOLD   = TIER2_MIN

# ── Budget Caps ───────────────────────────────────────────────────────────────
BUDGET_AUTO_MAX_CAD    = float(os.getenv("BUDGET_AUTO_MAX_CAD",   "1000.0"))  # TIER-1 cap
BUDGET_REVIEW_MAX_CAD  = float(os.getenv("BUDGET_REVIEW_MAX_CAD", "5000.0"))  # TIER-2 cap
BUDGET_ESCALATE_USD    = float(os.getenv("BUDGET_ESCALATE_USD",   "5000.0"))  # TIER-3 hard stop

# ── CPA Rules ─────────────────────────────────────────────────────────────────
CPA_CAP_CAD          = float(os.getenv("CPA_CAP_CAD",          "8.0"))  # Max CPA before PAUSE/KILL
CPA_CONSECUTIVE_DAYS = int(os.getenv("CPA_CONSECUTIVE_DAYS",   "5"))    # Days above cap to trigger

# ── Ad Creative Pre-Flight ────────────────────────────────────────────────────
AD_P25_MIN          = float(os.getenv("AD_P25_MIN", "35.0"))            # p25 retention floor (%)
AD_PROHIBITED_WORDS = ["fix", "comfortable", "solve", "feel good"]      # Triggers REVISE

# ── Creator Authenticity ──────────────────────────────────────────────────────
CREATOR_AUTHENTICITY_MIN      = float(os.getenv("CREATOR_AUTHENTICITY_MIN",      "75.0"))
CREATOR_AUTHENTICITY_DROP_MAX = float(os.getenv("CREATOR_AUTHENTICITY_DROP_MAX", "10.0"))

# ── Quality Gate Auto-Tier ────────────────────────────────────────────────────
QG_TIER1_MIN_ACCURACY      = float(os.getenv("QG_TIER1_MIN_ACCURACY",      "0.85"))
QG_TIER2_DEMOTION_ACCURACY = float(os.getenv("QG_TIER2_DEMOTION_ACCURACY", "0.80"))

# ── Feature Flags ─────────────────────────────────────────────────────────────
ENABLE_NOTION    = bool(NOTION_TOKEN and NOTION_DATABASE_ID)
ENABLE_TELEGRAM  = bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)
ENABLE_OPENCLAW  = bool(OPENCLAW_API_URL)
USE_STUB_AI      = not bool(GEMINI_API_KEY)

ENVEE_AGENTS_URL = os.getenv("ENVEE_AGENTS_URL", "http://localhost:8000")
ENABLE_ENVEE     = bool(os.getenv("ENABLE_ENVEE", "True").lower() in ("true", "1", "yes"))

