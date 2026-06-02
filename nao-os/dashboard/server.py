"""
NAO-OS — Dashboard Server (Flask)
===================================
REST API + Web Interface + Multi-user support
Run: python dashboard/server.py
Access: http://localhost:5000
"""

import sys, os, json, csv, hashlib, secrets
os.environ.setdefault("PYTHONUTF8", "1")
from pathlib import Path
from datetime import datetime, timezone
from functools import wraps

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from flask import Flask, jsonify, request, send_from_directory, session, redirect
from flask_cors import CORS
import config
from core.nao_clone        import get_decision
from core.decision_router  import route
from core.execution_layer  import execute
from memory.memory         import log_decision, load_state, update_state_after_run
from quality.quality_gate  import evaluate, get_error_patterns

STATIC = Path(__file__).parent / "static"
USERS_FILE = config.MEMORY_DIR / "users.json"

app = Flask(__name__, static_folder=str(STATIC), static_url_path="")
app.secret_key = secrets.token_hex(32)
CORS(app, supports_credentials=True)


# ══════════════════════════════════════════════════════════════
# USER MANAGEMENT
# ══════════════════════════════════════════════════════════════

def _hash(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def _load_users() -> dict:
    if not USERS_FILE.exists():
        # Create default admin account
        users = {
            "admin": {"password": _hash("admin123"), "role": "admin", "name": "Administrator"},
            "user1": {"password": _hash("user123"),  "role": "user",  "name": "User 1"},
        }
        USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
        USERS_FILE.write_text(json.dumps(users, indent=2, ensure_ascii=False), encoding="utf-8")
        return users
    return json.loads(USERS_FILE.read_text(encoding="utf-8"))

def _save_users(users: dict):
    USERS_FILE.write_text(json.dumps(users, indent=2, ensure_ascii=False), encoding="utf-8")

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Not authenticated"}), 401
            return redirect("/login.html")
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            return jsonify({"error": "Not authenticated"}), 401
        users = _load_users()
        if users.get(session["username"], {}).get("role") != "admin":
            return jsonify({"error": "Admin access required"}), 403
        return f(*args, **kwargs)
    return decorated


# ══════════════════════════════════════════════════════════════
# STATIC PAGES
# ══════════════════════════════════════════════════════════════

@app.route("/")
def index():
    if "username" not in session:
        return redirect("/login.html")
    return send_from_directory(STATIC, "index.html")

@app.route("/login.html")
def login_page():
    return send_from_directory(STATIC, "login.html")


# ══════════════════════════════════════════════════════════════
# AUTH API
# ══════════════════════════════════════════════════════════════

@app.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")
    users = _load_users()
    user = users.get(username)
    if not user or user["password"] != _hash(password):
        return jsonify({"error": "Invalid username or password"}), 401
    session["username"] = username
    session["role"] = user["role"]
    session["name"] = user["name"]
    return jsonify({"success": True, "username": username, "role": user["role"], "name": user["name"]})

@app.route("/api/auth/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"success": True})

@app.route("/api/auth/me")
def api_me():
    if "username" not in session:
        return jsonify({"authenticated": False})
    return jsonify({
        "authenticated": True,
        "username": session["username"],
        "role": session.get("role"),
        "name": session.get("name"),
    })


# ══════════════════════════════════════════════════════════════
# DECISION API
# ══════════════════════════════════════════════════════════════

@app.route("/api/decide", methods=["POST"])
@login_required
def api_decide():
    data = request.get_json(silent=True) or {}
    input_text = (data.get("input") or "").strip()
    if not input_text:
        return jsonify({"error": "Field 'input' is required"}), 400
    try:
        dp = get_decision(input_text, quiet=True)
        rr = route(dp)
        er = _exec_silent(rr, input_text)
        log_decision(input_text, dp, rr, er)
        update_state_after_run(rr["route"], er.get("status", ""))
        # Tag with user
        _tag_last_decision(session["username"])
        return jsonify({
            "input":          input_text,
            "decision":       dp.get("decision", ""),
            "reasoning":      dp.get("reasoning", ""),
            "confidence":     dp.get("confidence", 0),
            "risk_level":     dp.get("risk_level", ""),
            "assumptions":    dp.get("assumptions", []),
            "flags":          dp.get("flags", []),
            "routing":        rr["route"],
            "routing_reason": rr["reason"],
            "status":         er.get("status", ""),
            "user":           session["username"],
            "timestamp":      datetime.now(timezone.utc).isoformat(),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def _tag_last_decision(username: str):
    """Tag the last CSV row with the username."""
    if not config.DECISION_LOG_PATH.exists():
        return
    with open(config.DECISION_LOG_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return
    if "user" not in rows[-1]:
        return
    rows[-1]["user"] = username
    with open(config.DECISION_LOG_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[-1].keys()))
        writer.writeheader()
        writer.writerows(rows)


@app.route("/api/decisions")
@login_required
def api_decisions():
    limit  = int(request.args.get("limit", 50))
    user_f = request.args.get("user", "")
    if not config.DECISION_LOG_PATH.exists():
        return jsonify([])
    with open(config.DECISION_LOG_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    # Non-admin: only own decisions
    if session.get("role") != "admin" and not user_f:
        user_f = session["username"]
    if user_f:
        rows = [r for r in rows if r.get("user","") == user_f or r.get("user","") == ""]
    rows.reverse()
    return jsonify(rows[:limit])


@app.route("/api/metrics")
@login_required
def api_metrics():
    metrics  = evaluate()
    patterns = get_error_patterns()
    return jsonify({"metrics": metrics, "patterns": patterns})


@app.route("/api/smart_router/scores")
@login_required
def api_smart_router_scores():
    scores_path = config.MEMORY_DIR / "performance_scores.json"
    if not scores_path.exists():
        return jsonify({})
    try:
        data = json.loads(scores_path.read_text(encoding="utf-8"))
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/state")
@login_required
def api_state():
    state = load_state()
    state["mode"]  = "LIVE" if not config.USE_STUB_AI else "LOCAL"
    state["model"] = config.GEMINI_MODEL
    state["current_user"] = session.get("username")
    return jsonify(state)


@app.route("/api/feedback", methods=["POST"])
@login_required
def api_feedback():
    data       = request.get_json(silent=True) or {}
    row_index  = data.get("index")
    override   = bool(data.get("override", False))
    human_dec  = data.get("human_decision", "") or ""
    outcome    = data.get("outcome", "") or ""

    # BUG FIX 1: JSON may deliver index as float (e.g. 0.0) — always cast to int
    if row_index is None:
        return jsonify({"error": "Index is required"}), 400
    try:
        row_index = int(row_index)
    except (TypeError, ValueError):
        return jsonify({"error": "Index must be an integer"}), 400

    if not config.DECISION_LOG_PATH.exists():
        return jsonify({"error": "No decisions logged yet"}), 404

    with open(config.DECISION_LOG_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if row_index < 0 or row_index >= len(rows):
        return jsonify({"error": f"Invalid index {row_index} (log has {len(rows)} entries)"}), 400

    row = rows[row_index]
    row["human_override"] = "YES" if override else "NO"
    row["outcome"] = outcome or ("Validated by human" if not override else human_dec[:200])

    # Write updated CSV
    with open(config.DECISION_LOG_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # BUG FIX 2: persist to feedback_log.json (learning loop — same as CLI)
    feedback_log = config.MEMORY_DIR / "feedback_log.json"
    _append_json_entry(feedback_log, {
        "timestamp":      datetime.now(timezone.utc).isoformat(),
        "decision_index": row_index,
        "nao_decision":   row.get("decision", ""),
        "human_decision": human_dec,
        "overridden":     override,
        "routing":        row.get("routing", ""),
        "confidence":     row.get("confidence", ""),
        "outcome":        row["outcome"],
        "reviewed_by":    session.get("username", "unknown"),
    })

    # BUG FIX 3: mark matching pending_review.json entry as REVIEWED
    pending_path = config.MEMORY_DIR / "pending_review.json"
    if pending_path.exists():
        try:
            pending = json.loads(pending_path.read_text(encoding="utf-8"))
            for entry in pending:
                if entry.get("status") == "PENDING" and entry.get("input", "")[:100] == row.get("input", "")[:100]:
                    entry["status"] = "REVIEWED"
                    entry["reviewed_by"] = session.get("username", "unknown")
                    entry["reviewed_at"] = datetime.now(timezone.utc).isoformat()
                    break
            pending_path.write_text(json.dumps(pending, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass  # non-blocking — do not fail the feedback write

    return jsonify({"success": True, "override": override, "outcome": row["outcome"]})


# ══════════════════════════════════════════════════════════════
# ADMIN API — User Management
# ══════════════════════════════════════════════════════════════

@app.route("/api/admin/users")
@admin_required
def api_list_users():
    users = _load_users()
    return jsonify([
        {"username": k, "name": v["name"], "role": v["role"]}
        for k, v in users.items()
    ])

@app.route("/api/admin/users", methods=["POST"])
@admin_required
def api_create_user():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")
    name     = data.get("name", username)
    role     = data.get("role", "user")
    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400
    users = _load_users()
    if username in users:
        return jsonify({"error": "Username already exists"}), 409
    users[username] = {"password": _hash(password), "role": role, "name": name}
    _save_users(users)
    return jsonify({"success": True, "username": username})

@app.route("/api/admin/users/<username>", methods=["DELETE"])
@admin_required
def api_delete_user(username):
    if username == session["username"]:
        return jsonify({"error": "Cannot delete your own account"}), 400
    users = _load_users()
    if username not in users:
        return jsonify({"error": "User not found"}), 404
    del users[username]
    _save_users(users)
    return jsonify({"success": True})

@app.route("/api/admin/users/<username>/password", methods=["PUT"])
@admin_required
def api_change_password(username):
    data     = request.get_json(silent=True) or {}
    password = data.get("password", "")
    if not password:
        return jsonify({"error": "Password is required"}), 400
    users = _load_users()
    if username not in users:
        return jsonify({"error": "User not found"}), 404
    users[username]["password"] = _hash(password)
    _save_users(users)
    return jsonify({"success": True})


# ══════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════

def _exec_silent(rr, input_text):
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = execute(rr, input_text)
    return result


def _append_json_entry(path: Path, entry: dict):
    """Append one entry to a JSON array file (creates file if missing)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = []
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = []
    data.append(entry)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    mode = "LIVE (Gemini)" if not config.USE_STUB_AI else "LOCAL ENGINE"
    print(f"""
  ╔══════════════════════════════════════════╗
  ║  NAO-OS Dashboard — Multi-User Server   ║
  ╠══════════════════════════════════════════╣
  ║  URL     : http://localhost:5000         ║
  ║  Mode    : {mode:<30} ║
  ║  Admin   : admin / admin123             ║
  ║  User    : user1 / user123              ║
  ╚══════════════════════════════════════════╝
    """)
    app.run(host="0.0.0.0", port=5000, debug=False)
