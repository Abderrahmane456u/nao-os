"""
NAO-OS -- core/agent_coordinator.py
=====================================
Orchestrates all specialized agents BEFORE the AI brain is called.

Flow:
  1. Run FinanceAgent  -- detects amounts, CPA, budget levels
  2. Run LegalAgent    -- detects legal risk, irreversible actions
  3. Run ResearchAgent -- looks up similar past decisions

All findings are merged into a single enriched context dict
that gets injected into nao_clone.get_decision() as extra prompt context.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.finance_agent  import FinanceAgent
from core.legal_agent    import LegalAgent
from core.research_agent import ResearchAgent


def enrich_context(input_text: str, metrics: dict = None) -> dict:
    """
    Run all agents and collect their findings.

    Args:
        input_text : raw user input
        metrics    : optional live campaign data (CPA, p25, budget, etc.)

    Returns:
        dict with all agent findings, merged flags, and total confidence adjustment
    """
    metrics = metrics or {}

    # -- Run all agents ---------------------------------------------------
    finance_result  = FinanceAgent().analyze(input_text, metrics)
    legal_result    = LegalAgent().analyze(input_text, metrics)
    research_result = ResearchAgent().analyze(input_text, metrics)

    agents = [finance_result, legal_result, research_result]

    # -- Merge all flags --------------------------------------------------
    all_flags = []
    for agent in agents:
        all_flags.extend(agent.get("flags", []))

    # -- Sum confidence adjustments ---------------------------------------
    total_adjustment = sum(a.get("confidence_adjustment", 0.0) for a in agents)

    # -- Build enriched context -------------------------------------------
    context = {
        "agents": {
            "finance":  finance_result,
            "legal":    legal_result,
            "research": research_result,
        },
        "merged_flags":           list(set(all_flags)),
        "total_conf_adjustment":  round(total_adjustment, 3),
        "summary":                _build_summary(agents),
    }

    return context


def format_context_for_prompt(context: dict) -> str:
    """
    Format agent context as a readable string block
    to inject into the Gemini / Local Engine prompt.
    """
    if not context:
        return ""

    lines = ["\n\n=== AGENT CONTEXT (pre-analysis by specialized agents) ==="]

    for agent_name, result in context.get("agents", {}).items():
        lines.append(f"\n[{agent_name.upper()} AGENT]")
        lines.append(result.get("findings", "No findings."))
        if result.get("flags"):
            lines.append(f"Flags: {', '.join(result['flags'])}")
        adj = result.get("confidence_adjustment", 0)
        if adj != 0:
            sign = "+" if adj > 0 else ""
            lines.append(f"Confidence adjustment: {sign}{adj:.2f}")

    total_adj = context.get("total_conf_adjustment", 0)
    all_flags = context.get("merged_flags", [])

    lines.append(f"\n[COORDINATOR SUMMARY]")
    lines.append(f"Total confidence adjustment: {'+' if total_adj >= 0 else ''}{total_adj:.2f}")
    if all_flags:
        lines.append(f"All flags raised: {', '.join(all_flags)}")
    lines.append("=== END AGENT CONTEXT ===")

    return "\n".join(lines)


def _build_summary(agents: list) -> str:
    """Build a one-line summary of all agent findings."""
    parts = []
    for a in agents:
        name = a.get("agent", "?").upper()
        adj  = a.get("confidence_adjustment", 0)
        flag_count = len(a.get("flags", []))
        sign = "+" if adj >= 0 else ""
        parts.append(f"{name}(adj={sign}{adj:.2f}, flags={flag_count})")
    return " | ".join(parts)
