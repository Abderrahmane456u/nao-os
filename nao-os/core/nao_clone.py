"""
NAO-OS — nao_clone.py
======================
AI Brain: Gemini LIVE if API key available, otherwise smart local rule engine.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config


def _load_system_prompt() -> str:
    parts = []
    for path in [config.AXIOMS_PATH, config.VOICE_EXAMPLES_PATH]:
        if path.exists():
            parts.append(path.read_text(encoding="utf-8"))
    return "\n\n---\n\n".join(parts)


def _parse_json_response(text: str) -> dict:
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return json.loads(match.group(1))
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))
    raise ValueError(f"No valid JSON found:\n{text[:300]}")


# ── SMART LOCAL ENGINE ────────────────────────────────────────────────────────
def _smart_local_decision(input_text: str, quiet: bool = False) -> dict:
    """
    Analyzes input and generates a real decision without API.
    Uses keyword matching + financial amount detection.
    """
    if not quiet:
        print("  [LOCAL ENGINE] Analyzing with business rules (Gemini quota exhausted)")

    text = input_text.lower()

    # ── Detect financial amounts ──────────────────────────────────────────────
    amounts = re.findall(r"(\d[\d\s\.]*)\s*(?:euro|euros|€|dh|mad|dollar|\$|k€|k\$)", text)
    max_amount = 0
    for a in amounts:
        try:
            val = float(a.replace(" ", "").replace(".", ""))
            if "k" in text[text.find(a):text.find(a)+10]:
                val *= 1000
            max_amount = max(max_amount, val)
        except Exception:
            pass

    # ── Business rules by category ────────────────────────────────────────────
    rules = [
        (["terminat", "rescind", "cancel contract", "résilier", "résiliation"],
         "Contract Termination",
         "DO NOT proceed without legal advice. Review notice period clauses and potential penalties before any action.",
         "HIGH", 0.52),

        (["fire", "layoff", "dismiss", "licenci", "terminate employee"],
         "HR Termination",
         "STOP — consult the HR legal team and verify full legal compliance before proceeding.",
         "HIGH", 0.48),

        (["invest", "funding", "capital raise", "venture"],
         "Investment Decision",
         "Submit to financial committee with ROI analysis, risk plan, and 3-year projection. Do not decide alone.",
         "HIGH", 0.58),

        (["sign", "signing", "contract", "agreement", "signer", "contrat"],
         "Contract Signing",
         "Proceed with signing after legal review of key clauses (liability, payment terms, termination conditions).",
         "MEDIUM", 0.76),

        (["hire", "recruit", "candidate", "onboard employee", "recrut", "embauche"],
         "Recruitment",
         "Validate profile with hiring manager. Schedule 2 technical interviews + 1 HR interview before final decision.",
         "MEDIUM", 0.79),

        (["supplier", "vendor", "subcontract", "fournisseur", "prestataire"],
         "Supplier Management",
         "Evaluate performance over the last 3 months, compare 3 competing offers, then decide on renewal.",
         "MEDIUM", 0.74),

        (["renew", "renewal", "extend", "extension", "renouveler"],
         "Contract Renewal",
         "Renew subject to KPI audit of past performance. Renegotiate terms if performance is below 80%.",
         "LOW", 0.85),

        (["budget", "funding request", "allocation", "expenditure", "spending"],
         "Budget Approval",
         "Validate budget with CFO. Detail all expense items and include a 10% contingency margin.",
         "HIGH", 0.61),

        (["launch", "deploy", "release", "go-live", "production", "lancer"],
         "Product Launch / Deployment",
         "Deploy to staging environment first. Validate QA tests, define success KPIs and rollback plan.",
         "MEDIUM", 0.78),

        (["client", "customer", "onboard", "onboarding"],
         "Client Relationship",
         "Approve the onboarding. Assign an account manager and send the welcome kit within 48 hours.",
         "LOW", 0.88),

        (["partner", "partnership", "alliance", "collaboration", "joint venture"],
         "Strategic Partnership",
         "Conduct partner due diligence. Validate commercial synergies and define profit-sharing terms.",
         "MEDIUM", 0.71),

        (["refund", "reimburs", "chargeback", "dispute", "claim"],
         "Refund / Dispute",
         "Validate the refund per internal policy. Process within 5 business days. Document the reason.",
         "MEDIUM", 0.77),

        (["purchase", "buy", "procure", "acquisition", "order", "achat"],
         "Procurement",
         "Approve the purchase after comparing at least 3 quotes. Validate with the budget owner.",
         "MEDIUM", 0.80),

        (["price", "pricing", "discount", "rebate", "reduction", "remise"],
         "Pricing Decision",
         "Validate the discount with the sales manager. Max 20% without executive approval. Above that: submit to C-suite.",
         "MEDIUM", 0.75),

        (["strateg", "pivot", "transform", "restructur"],
         "Strategic Decision",
         "Escalate to executive committee or CEO. This type of decision requires top-level validation.",
         "HIGH", 0.55),

        (["urgent", "asap", "immediate", "critical", "emergency"],
         "Urgent Decision",
         "Identify the minimum necessary action now, execute it, then escalate for the complete strategy.",
         "MEDIUM", 0.72),

        (["script", "viral", "creative brief", "content brief", "heygen", "arcads", "klaviyo"],
         "Marketing Brief / Content Creation",
         "Approve the execution of the viral script or creator brief generator for Envee brand.",
         "LOW", 0.88),

        (["finance", "economic", "burn rate", "margin", "contribution margin", "revenue"],
         "Financial Snapshot",
         "Approve the execution of the Envee-Agents Financial Brain snapshot analysis.",
         "LOW", 0.87),

        (["logistics", "fulfillment", "shipping", "supplier", "dropshipping", "sync order"],
         "Logistics Audit",
         "Approve the Envee logistics sync and supplier status review.",
         "LOW", 0.86),
    ]

    # ── Match rule ────────────────────────────────────────────────────────────
    matched_type     = "Operational Decision"
    matched_decision = "Analyze the impact, validate with the direct manager, document the decision, then proceed."
    matched_risk     = "LOW"
    matched_conf     = 0.82

    for keywords, dtype, decision, risk, conf in rules:
        if any(kw in text for kw in keywords):
            matched_type     = dtype
            matched_decision = decision
            matched_risk     = risk
            matched_conf     = conf
            break

    # ── Adjust for financial amount ───────────────────────────────────────────
    amount_str = ""
    if max_amount > 0:
        amount_str = f" (Amount: ${int(max_amount):,})"
        if max_amount > 50000:
            matched_risk = "HIGH"
            matched_conf = min(matched_conf, 0.60)
            matched_decision += f" WARNING: amount of ${int(max_amount):,} detected — executive approval mandatory."
        elif max_amount > 10000 and matched_risk == "LOW":
            matched_risk = "MEDIUM"
            matched_conf = min(matched_conf, 0.78)

    # ── Build reasoning ───────────────────────────────────────────────────────
    reasoning = (
        f"1. Decision type identified: {matched_type}.\n"
        f"2. Risk level assessed: {matched_risk}{amount_str}.\n"
        f"3. Business rules applied from axioms.md.\n"
        f"4. Confidence: {matched_conf:.2f} — "
        + ("Automatic execution possible." if matched_conf >= 0.85
           else "Human validation recommended." if matched_conf >= 0.60
           else "Escalation required.")
    )

    flags = ["LOCAL_ENGINE"]
    if max_amount > 10000:
        flags.append(f"HIGH_AMOUNT:{int(max_amount)}")
    if matched_risk == "HIGH":
        flags.append("HIGH_RISK_DETECTED")

    return {
        "decision":    matched_decision,
        "reasoning":   reasoning,
        "confidence":  matched_conf,
        "risk_level":  matched_risk,
        "assumptions": [
            f"Decision categorized as: {matched_type}",
            "Local analysis — enable Gemini for full AI-powered decisions",
        ],
        "flags": flags,
    }


# ── LIVE MODE (Gemini) ────────────────────────────────────────────────────────
def _live_decision(input_text: str, context: dict = None) -> dict:
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        raise ImportError("Run: pip install google-genai")

    # Inject agent context into the prompt if available
    enriched_input = input_text
    if context:
        from core.agent_coordinator import format_context_for_prompt
        enriched_input = input_text + format_context_for_prompt(context)

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    response = client.models.generate_content(
        model=config.GEMINI_MODEL,
        contents=enriched_input,
        config=types.GenerateContentConfig(
            system_instruction=_load_system_prompt(),
            temperature=0.3,
            max_output_tokens=1024,
        ),
    )
    return _parse_json_response(response.text)


# ── PUBLIC API ────────────────────────────────────────────────────────────────
def get_decision(input_text: str, quiet: bool = False, context: dict = None) -> dict:
    """
    Main brain entry point.

    Args:
        input_text : the user's decision question
        quiet      : suppress print output
        context    : enriched context dict from agent_coordinator.enrich_context()
                     Agent findings are injected into the AI prompt when provided.
    """
    if not input_text or not input_text.strip():
        return {
            "decision":    "No input provided.",
            "reasoning":   "The input field is empty.",
            "confidence":  0.0,
            "risk_level":  "HIGH",
            "assumptions": [],
            "flags":       ["EMPTY_INPUT"],
        }

    # LIVE: Gemini API (agent context injected into prompt)
    if not config.USE_STUB_AI:
        try:
            return _live_decision(input_text, context=context)
        except Exception as e:
            if not quiet:
                print(f"  [Gemini ERROR] {str(e)[:120]}")
                print("  Switching to local engine.")

    # LOCAL: smart rule-based engine
    # Merge agent flags + apply confidence adjustment from agents
    result = _smart_local_decision(input_text, quiet=quiet)
    if context:
        merged_flags = list(set(result.get("flags", []) + context.get("merged_flags", [])))
        result["flags"] = merged_flags
        adj = context.get("total_conf_adjustment", 0.0)
        result["confidence"] = round(max(0.0, min(1.0, result["confidence"] + adj)), 4)
    return result


if __name__ == "__main__":
    test = " ".join(sys.argv[1:]) or "Should we sign the contract with Dupont SA for $15,000?"
    result = get_decision(test)
    print(json.dumps(result, indent=2, ensure_ascii=False))
