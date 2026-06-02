"""
NAO-OS — run.py
===============
Main orchestrator. Entry point for the full decision pipeline.

Usage:
    python run.py "Your decision question here"
    python run.py --report          (quality gate report)
    python run.py --state           (system state)
    python run.py --interactive     (interactive REPL)
    python run.py --feedback        (record human validation)
"""

import sys
import os
import json
import argparse
from pathlib import Path
from datetime import datetime, timezone

# ── Force UTF-8 on Windows (automatic — no $env:PYTHONUTF8=1 needed) ─────────
os.environ.setdefault("PYTHONUTF8", "1")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# ── Ensure project root is in path ───────────────────────────────────────────
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

import config
from core.nao_clone          import get_decision
from core.decision_router    import route, preflight_check
from core.execution_layer    import execute
from core.agent_coordinator  import enrich_context
from memory.memory           import log_decision, load_state, update_state_after_run
from quality.quality_gate    import generate_report, weekly_quality_gate


# ── ANSI Colors ──────────────────────────────────────────────────────────────
class C:
    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    RED    = "\033[91m"
    BLUE   = "\033[94m"
    CYAN   = "\033[96m"
    GRAY   = "\033[90m"
    WHITE  = "\033[97m"

ROUTE_COLOR = {
    "AUTO":     C.GREEN,
    "REVIEW":   C.YELLOW,
    "ESCALATE": C.RED,
}

SEP  = f"{C.GRAY}{'─'*62}{C.RESET}"
SEP2 = f"{C.GRAY}{'═'*62}{C.RESET}"


def _banner():
    mode = "STUB MODE — add ANTHROPIC_API_KEY to .env" if config.USE_STUB_AI else "LIVE MODE — Claude API active"
    mode_color = C.YELLOW if config.USE_STUB_AI else C.GREEN
    print(f"""
{SEP2}
{C.CYAN}{C.BOLD}  NAO-OS  —  AI Decision Orchestration System  v1.0{C.RESET}
{SEP2}
  Mode : {mode_color}{mode}{C.RESET}
{SEP2}""")


# ── Pipeline ──────────────────────────────────────────────────────────────────
def run_pipeline(input_text: str, verbose: bool = True, quiet: bool = False,
                 metrics: dict = None) -> dict:
    """Execute the full NAO-OS pipeline for a given input."""
    metrics = metrics or {}

    if verbose:
        print(f"\n{SEP}")
        print(f"  {C.BLUE}INPUT{C.RESET}  {input_text}")
        print(SEP)

    # Step 0 -- Pre-Flight Hard Stops (deterministic, before AI)
    if not quiet:
        print(f"\n  {C.CYAN}[0/4] Pre-flight check...{C.RESET}")
    preflight = preflight_check(input_text, metrics)
    if preflight:
        action = preflight.get("preflight_action", "HARD_STOP")
        color  = ROUTE_COLOR.get(preflight["route"], C.RED)
        if not quiet:
            print(f"       {C.RED}HARD STOP{C.RESET} [{action}] {preflight['reason'][:70]}")
        # Skip AI -- log and return immediately
        execution_result = {"status": f"PREFLIGHT_{action}", "action_taken": preflight["reason"], "notes": []}
        log_decision(input_text, preflight["payload"], preflight, execution_result)
        update_state_after_run(preflight["route"], execution_result["status"])
        if verbose:
            print(f"\n{SEP}")
            print(f"  RESULT  {color}{C.BOLD}{preflight['route']}{C.RESET}   "
                  f"Action: {C.BOLD}{action}{C.RESET}   Status: PREFLIGHT")
            print(SEP + "\n")
        return {"input": input_text, "decision": preflight["payload"],
                "routing": preflight, "execution": execution_result, "preflight": True}

    # Step 0.5 -- Agent enrichment (runs AFTER preflight, BEFORE brain)
    if not quiet:
        print(f"\n  {C.CYAN}[0.5/4] Agents collecting context...{C.RESET}")
    agent_context = enrich_context(input_text, metrics)
    if not quiet and agent_context.get("merged_flags"):
        print(f"       Agent flags  {C.YELLOW}{agent_context['merged_flags']}{C.RESET}")
        adj = agent_context.get("total_conf_adjustment", 0)
        sign = "+" if adj >= 0 else ""
        print(f"       Conf adjust  {C.GRAY}{sign}{adj:.2f}{C.RESET}")

    # Step 1 -- AI Decision (brain receives enriched context)
    if not quiet:
        print(f"\n  {C.CYAN}[1/4] NAO is thinking...{C.RESET}")
    decision_payload = get_decision(input_text, quiet=quiet, context=agent_context)

    confidence = decision_payload.get("confidence", 0)
    risk       = decision_payload.get("risk_level", "?")
    decision   = decision_payload.get("decision", "")

    if not quiet:
        print(f"       Decision    {C.WHITE}{decision[:72]}{C.RESET}")
        print(f"       Confidence  {C.BOLD}{confidence:.2f}{C.RESET}   Risk: {risk}")

    # Step 2 -- Route (Tier-1 / Tier-2 / Tier-3)
    if not quiet:
        print(f"\n  {C.CYAN}[2/4] Routing (tiered)...{C.RESET}")
    routing_result = route(decision_payload, metrics=metrics)
    route_label    = routing_result["route"]
    color          = ROUTE_COLOR.get(route_label, C.RESET)

    if not quiet:
        print(f"       Route   {color}{C.BOLD}{route_label}{C.RESET}")
        print(f"       Reason  {C.GRAY}{routing_result['reason']}{C.RESET}")

    # Step 3 -- Execute
    if not quiet:
        print(f"\n  {C.CYAN}[3/4] Executing...{C.RESET}")
    execution_result = _execute_quiet(routing_result, input_text, quiet)

    if not quiet:
        print(f"       Status  {C.BOLD}{execution_result.get('status','?')}{C.RESET}")
        for note in execution_result.get("notes", []):
            print(f"       {C.GRAY}{note}{C.RESET}")

    # Step 4 -- Memory
    if not quiet:
        print(f"\n  {C.CYAN}[4/4] Saving to memory...{C.RESET}")
    log_decision(input_text, decision_payload, routing_result, execution_result)
    update_state_after_run(route_label, execution_result.get("status", ""))
    if not quiet:
        print(f"       {C.GRAY}Logged to decision_log.csv{C.RESET}")

    # Summary
    if verbose:
        print(f"\n{SEP}")
        print(f"  RESULT  {color}{C.BOLD}{route_label}{C.RESET}   "
              f"Confidence: {C.BOLD}{confidence:.2f}{C.RESET}   "
              f"Status: {C.BOLD}{execution_result.get('status')}{C.RESET}")
        print(SEP + "\n")

    return {
        "input":     input_text,
        "decision":  decision_payload,
        "routing":   routing_result,
        "execution": execution_result,
    }


def _execute_quiet(routing_result, input_text, quiet):
    """Execute without the extra prints from execution_layer when in quiet mode."""
    import io, contextlib
    if quiet:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            result = execute(routing_result, input_text)
        return result
    return execute(routing_result, input_text)


# ── Human Feedback (Learning Loop) ───────────────────────────────────────────
def record_human_feedback():
    """
    Interactive wizard to record a human validation or correction.
    This is the core of the Continuous Feedback Learning System.
    """
    import csv

    _banner()
    print(f"\n{C.CYAN}{C.BOLD}  HUMAN FEEDBACK — Learning Loop{C.RESET}")
    print(f"  Record your validation or correction of a NAO decision.\n")

    # Load last N decisions
    if not config.DECISION_LOG_PATH.exists():
        print(f"  {C.YELLOW}No decisions logged yet. Run a decision first.{C.RESET}")
        return

    with open(config.DECISION_LOG_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        print(f"  {C.YELLOW}No decisions found in log.{C.RESET}")
        return

    # Show last 5 decisions
    recent = rows[-5:]
    print(f"  {C.BOLD}Recent decisions:{C.RESET}")
    print(f"  {C.GRAY}{'─'*58}{C.RESET}")
    for i, row in enumerate(recent):
        idx     = len(rows) - len(recent) + i
        ts      = row["timestamp"][:16].replace("T", " ")
        routing = row["routing"]
        color   = ROUTE_COLOR.get(routing, C.RESET)
        decision_short = row["decision"][:50]
        override = row.get("human_override", "NO")
        mark = f"{C.GREEN}OK{C.RESET}" if override == "NO" else f"{C.RED}OVERRIDDEN{C.RESET}"
        print(f"  [{idx}] {C.GRAY}{ts}{C.RESET}  {color}{routing:8}{C.RESET}  {decision_short}  [{mark}]")

    print(f"  {C.GRAY}{'─'*58}{C.RESET}\n")

    # Select decision
    try:
        sel = input(f"  {C.BOLD}Enter decision number to review (or Enter for latest): {C.RESET}").strip()
        row_idx = int(sel) if sel else len(rows) - 1
        row = rows[row_idx]
    except (ValueError, IndexError):
        print(f"  {C.RED}Invalid selection.{C.RESET}")
        return

    print(f"\n  {C.BOLD}Decision #{row_idx}:{C.RESET}")
    print(f"  Input    : {row['input'][:80]}")
    print(f"  Decision : {row['decision'][:80]}")
    print(f"  Routing  : {row['routing']}   Confidence: {row['confidence']}")
    print(f"  Status   : {row['human_override']}")

    print(f"\n  {C.BOLD}Was this decision CORRECT?{C.RESET}")
    print(f"  {C.GREEN}[1]{C.RESET} Yes — Correct, accept as-is")
    print(f"  {C.RED}[2]{C.RESET} No  — Override with my own decision")
    print(f"  {C.GRAY}[0]{C.RESET} Cancel\n")

    choice = input(f"  {C.BOLD}Your choice: {C.RESET}").strip()

    if choice == "0" or not choice:
        print(f"  Cancelled.")
        return

    human_decision = row["decision"]
    override_flag  = "NO"

    if choice == "2":
        human_decision = input(f"\n  {C.BOLD}Enter your correct decision: {C.RESET}").strip()
        if not human_decision:
            print(f"  {C.RED}Empty input — cancelled.{C.RESET}")
            return
        override_flag = "YES"

    outcome = input(f"  {C.BOLD}Outcome/notes (optional, press Enter to skip): {C.RESET}").strip()

    # Write back to CSV
    rows[row_idx]["human_override"] = override_flag
    rows[row_idx]["outcome"]        = outcome or ("Validated by human" if override_flag == "NO" else human_decision[:200])

    fieldnames = list(rows[0].keys())
    with open(config.DECISION_LOG_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # Log to feedback file
    feedback_log = config.MEMORY_DIR / "feedback_log.json"
    _append_json(feedback_log, {
        "timestamp":       datetime.now(timezone.utc).isoformat(),
        "decision_index":  row_idx,
        "nao_decision":    row["decision"],
        "human_decision":  human_decision,
        "overridden":      override_flag == "YES",
        "routing":         row["routing"],
        "confidence":      row["confidence"],
        "outcome":         outcome,
    })

    if override_flag == "YES":
        print(f"\n  {C.RED}{C.BOLD}Override recorded.{C.RESET}")
        print(f"  NAO said  : {row['decision'][:60]}")
        print(f"  You said  : {human_decision[:60]}")
        _show_improvement_tip(row)
    else:
        print(f"\n  {C.GREEN}{C.BOLD}Validation recorded. NAO was correct.{C.RESET}")

    print(f"\n  Saved to decision_log.csv + feedback_log.json")
    print(f"  Run {C.BOLD}python run.py --report{C.RESET} to see updated accuracy.\n")


def _show_improvement_tip(row: dict):
    """Print a tip on which axiom to improve based on the error type."""
    print(f"\n  {C.YELLOW}{C.BOLD}Learning tip:{C.RESET}")
    routing = row.get("routing", "")
    risk    = row.get("risk_level", "")

    if routing == "AUTO" and risk != "LOW":
        print(f"  -> NAO auto-executed a non-LOW risk decision.")
        print(f"     Consider lowering AUTO_THRESHOLD in .env or adding a risk rule in axioms.md")
    elif routing == "REVIEW":
        print(f"  -> NAO sent to REVIEW. If this should be AUTO, raise AUTO_THRESHOLD.")
    elif routing == "ESCALATE":
        print(f"  -> NAO escalated. If this was safe, add a clarifying rule in axioms.md")
    else:
        print(f"  -> Update brain/axioms.md with a rule that covers this case.")
    print(f"     File: {config.AXIOMS_PATH}\n")


def _append_json(path: Path, entry: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = []
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = []
    data.append(entry)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


# ── Interactive Mode ──────────────────────────────────────────────────────────
def interactive_mode():
    """Run in interactive REPL mode."""
    _banner()
    print(f"  {C.YELLOW}Commands: type your question | 'report' | 'state' | 'feedback' | 'exit'{C.RESET}\n")

    while True:
        try:
            user_input = input(f"{C.BOLD}{C.CYAN}NAO > {C.RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit", "q"):
            print("Goodbye!")
            break
        if user_input.lower() == "report":
            generate_report()
            continue
        if user_input.lower() == "state":
            state = load_state()
            print(json.dumps(state, indent=2))
            continue
        if user_input.lower() == "feedback":
            record_human_feedback()
            continue
        if user_input.lower() == "help":
            _print_help()
            continue

        run_pipeline(user_input)


def _print_help():
    print(f"""
  {C.BOLD}Available commands:{C.RESET}
  {C.CYAN}<your question>{C.RESET}  Run NAO decision pipeline
  {C.CYAN}report{C.RESET}           Quality gate report (accuracy, drift)
  {C.CYAN}state{C.RESET}            Current system state
  {C.CYAN}feedback{C.RESET}         Record human validation/correction (learning loop)
  {C.CYAN}exit{C.RESET}             Quit
""")


# ── CLI ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="NAO-OS — AI Decision Orchestration System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run.py "Should we approve client X?"
  python run.py --interactive
  python run.py --feedback
  python run.py --report
  python run.py --state
        """,
    )
    parser.add_argument("input",         nargs="*",        help="Decision question")
    parser.add_argument("--report",      action="store_true", help="Quality gate report")
    parser.add_argument("--state",       action="store_true", help="System state")
    parser.add_argument("--interactive", action="store_true", help="Interactive REPL mode")
    parser.add_argument("--feedback",    action="store_true", help="Record human feedback")
    parser.add_argument("--dashboard",   action="store_true", help="Start Flask dashboard server")
    parser.add_argument("--json",        action="store_true", help="Output as JSON")
    parser.add_argument("--weekly",      action="store_true", help="Run weekly quality gate (force)")

    args = parser.parse_args()

    if args.dashboard:
        import subprocess
        print(f"\n  Starting NAO-OS Dashboard Server...")
        try:
            subprocess.run([sys.executable, "dashboard/server.py"])
        except KeyboardInterrupt:
            print("\n  Dashboard server stopped.")
        return

    if args.report:
        generate_report()
        return

    if args.weekly:
        weekly_quality_gate(force=True)
        return

    if args.state:
        state = load_state()
        print(json.dumps(state, indent=2))
        return

    if args.feedback:
        record_human_feedback()
        return

    if args.interactive or not args.input:
        interactive_mode()
        return

    _banner()
    input_text = " ".join(args.input)
    result = run_pipeline(input_text)

    if args.json:
        output = {
            "input":      result["input"],
            "decision":   result["decision"].get("decision", ""),
            "confidence": result["decision"].get("confidence", 0),
            "routing":    result["routing"]["route"],
            "status":     result["execution"]["status"],
        }
        print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
