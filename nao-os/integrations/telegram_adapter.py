"""
NAO-OS — telegram_adapter.py
=============================
Sends one-way alert messages to a Telegram chat.

Setup:
  1. Create a bot: https://t.me/BotFather → /newbot
  2. Get your chat ID: https://t.me/userinfobot
  3. Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config

TELEGRAM_API_BASE = "https://api.telegram.org"


def send_alert(message: str) -> bool:
    """
    Send a text alert to the configured Telegram chat.
    Returns True on success, False on failure.
    """
    if not config.ENABLE_TELEGRAM:
        print("  [Telegram] Skipped — no credentials configured.")
        return False

    try:
        import requests
    except ImportError:
        print("  [Telegram] ⚠️ requests not installed. Run: pip install requests")
        return False

    url  = f"{TELEGRAM_API_BASE}/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    data = {
        "chat_id":    config.TELEGRAM_CHAT_ID,
        "text":       f"🤖 NAO-OS\n\n{message}",
        "parse_mode": "HTML",
    }

    try:
        resp = requests.post(url, data=data, timeout=10)
        if resp.status_code == 200:
            print("  [Telegram] ✅ Alert sent")
            return True
        else:
            print(f"  [Telegram] ❌ Failed: {resp.status_code} — {resp.text[:200]}")
            return False
    except Exception as e:
        print(f"  [Telegram] ⚠️ Error: {e}")
        return False


def send_review_request(decision: str, confidence: float, reason: str) -> bool:
    """Convenience wrapper for REVIEW alerts."""
    msg = (
        f"🔍 <b>REVIEW REQUIRED</b>\n\n"
        f"<b>Decision:</b> {decision[:300]}\n"
        f"<b>Confidence:</b> {confidence:.2f}\n"
        f"<b>Reason:</b> {reason}"
    )
    return send_alert(msg)


def send_escalation_alert(decision: str, confidence: float, reason: str) -> bool:
    """Convenience wrapper for ESCALATE alerts."""
    msg = (
        f"🚨 <b>ESCALATION — URGENT</b>\n\n"
        f"<b>Decision:</b> {decision[:300]}\n"
        f"<b>Confidence:</b> {confidence:.2f}\n"
        f"<b>Reason:</b> {reason}\n\n"
        f"⛔ Pipeline halted. Human action required."
    )
    return send_alert(msg)

def simulate_webhook_callback(task_name: str, provider: str, action: str):
    """
    Mock function to simulate receiving a Telegram inline button callback.
    In production, this would be a Flask/FastAPI endpoint.
    """
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from core.smart_email_router import log_outcome
    
    success = (action.lower() == 'approve')
    print(f'  [Telegram Webhook] Received callback: {action} for {task_name}')
    log_outcome(task_name, provider, success, user_action=action)

if __name__ == '__main__':
    # Test the webhook logic
    simulate_webhook_callback('email_classification', 'openai', 'Approve')
    simulate_webhook_callback('email_extraction', 'anthropic', 'Skip')

