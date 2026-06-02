"""
NAO-OS — smart_email_router.py
==============================
Smart Router v3: Dynamically routes email processing tasks to the best LLM provider
based on historical performance scores, and learns from user feedback.
"""

import json
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))
import config

SCORES_FILE = config.MEMORY_DIR / "performance_scores.json"
LOG_FILE = config.MEMORY_DIR / "performance_log.jsonl"

def _load_scores() -> dict:
    if SCORES_FILE.exists():
        try:
            return json.loads(SCORES_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}

def _save_scores(scores: dict):
    config.MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    SCORES_FILE.write_text(json.dumps(scores, indent=2), encoding="utf-8")

def get_best_provider(task_name: str) -> str:
    """Select the provider with the highest score for the given task."""
    scores = _load_scores()
    task_scores = scores.get(task_name, {})
    if not task_scores:
        return "gemini" # Default fallback
    
    # Return the provider with the max score
    best_provider = max(task_scores.items(), key=lambda x: x[1])[0]
    return best_provider

def run_task(task_name: str, payload: str) -> dict:
    """
    Step 1-3: Routes the task to the best provider.
    In a real environment, this would call the respective provider's API.
    """
    best_provider = get_best_provider(task_name)
    print(f"  [SmartRouter] Task '{task_name}' routed to -> {best_provider.upper()}")
    
    # Mocking the AI response for now
    result = {
        "provider_used": best_provider,
        "task": task_name,
        "status": "success",
        "mock_data": f"Processed {payload[:20]}..."
    }
    return result

def log_outcome(task_name: str, provider: str, success: bool, user_action: str = "Approve"):
    """
    Step 4: Log the outcome and update the performance scores (Learning Loop).
    """
    # 1. Update log file
    config.MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    log_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "task": task_name,
        "provider": provider,
        "user_action": user_action,
        "success": success
    }
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry) + "\n")
        
    print(f"  [SmartRouter] Logged outcome: {user_action} (Success: {success}) for {provider}")

    # 2. Recalculate score (simple moving average / penalty)
    scores = _load_scores()
    if task_name not in scores:
        scores[task_name] = {}
    
    current_score = scores[task_name].get(provider, 0.8)
    
    if success:
        new_score = min(1.0, current_score + 0.02)
    else:
        new_score = max(0.0, current_score - 0.05)
        
    scores[task_name][provider] = round(new_score, 3)
    _save_scores(scores)
    print(f"  [SmartRouter] Updated {provider} score for {task_name} -> {new_score}")

# ── Pipeline Execution ────────────────────────────────────────────────────────
def process_email_pipeline(email_text: str):
    print("\n--- Starting Smart Router Pipeline ---")
    
    # Step 1: Classification
    res_class = run_task("email_classification", email_text)
    
    # Step 2: Extraction
    res_extract = run_task("email_extraction", email_text)
    
    # Step 3: Decision
    res_decision = run_task("email_decision", email_text)
    
    print("--- Pipeline Paused for User Approval (Telegram) ---")
    return {
        "classification": res_class,
        "extraction": res_extract,
        "decision": res_decision
    }

if __name__ == "__main__":
    process_email_pipeline("Subject: Invoice 10992\nPlease pay this invoice ASAP.")
