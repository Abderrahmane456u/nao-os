"""
NAO-OS Configuration — v2 (Gemini)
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

load_dotenv(ROOT_DIR / ".env")

GEMINI_API_KEY  = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL    = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

NOTION_TOKEN       = os.getenv("NOTION_TOKEN", "")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID", "")
OPENCLAW_API_URL   = os.getenv("OPENCLAW_API_URL", "")

AUTO_THRESHOLD     = float(os.getenv("AUTO_THRESHOLD", "0.85"))
REVIEW_THRESHOLD   = float(os.getenv("REVIEW_THRESHOLD", "0.60"))

ENABLE_NOTION    = bool(NOTION_TOKEN and NOTION_DATABASE_ID)
ENABLE_TELEGRAM  = bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)
ENABLE_OPENCLAW  = bool(OPENCLAW_API_URL)
USE_STUB_AI      = not bool(GEMINI_API_KEY)
