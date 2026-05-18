"""
NAO-OS -- core/finance_agent.py
================================
Specialized agent: analyzes financial data from the input.
Detects amounts, CPA context, budget levels, and returns
structured findings to enrich the NAO brain prompt.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config


class FinanceAgent:
    name = "finance"

    def analyze(self, input_text: str, metrics: dict = None) -> dict:
        """
        Scan input for financial signals.
        Returns findings dict to be injected into brain context.
        """
        metrics = metrics or {}
        text    = input_text.lower()
        flags   = []
        notes   = []
        confidence_adjustment = 0.0

        # -- Detect amounts in CAD / USD / EUR ----------------------------
        amounts_raw = re.findall(
            r"(\d[\d\s,\.]*)\s*(?:cad|usd|eur|euro|euros|\$|€|k\$|k€|mad|dh)",
            text
        )
        amounts = []
        for a in amounts_raw:
            try:
                val = float(a.replace(" ", "").replace(",", "").replace(".", ""))
                amounts.append(val)
            except ValueError:
                pass

        max_amount = max(amounts) if amounts else metrics.get("amount_cad", 0.0)

        # -- Budget level assessment --------------------------------------
        if max_amount > config.BUDGET_ESCALATE_USD:
            notes.append(f"Amount {max_amount:,.0f} exceeds absolute cap ({config.BUDGET_ESCALATE_USD:,.0f} USD) -- escalation required.")
            flags.append("BUDGET_EXCEEDS_CAP")
            confidence_adjustment = -0.20

        elif max_amount > config.BUDGET_AUTO_MAX_CAD:
            notes.append(f"Amount {max_amount:,.0f} exceeds AUTO cap ({config.BUDGET_AUTO_MAX_CAD:,.0f} CAD) -- review required.")
            flags.append("AMOUNT_ABOVE_AUTO_CAP")
            confidence_adjustment = -0.10

        elif max_amount > 0:
            notes.append(f"Amount {max_amount:,.0f} is within AUTO threshold (<= {config.BUDGET_AUTO_MAX_CAD:,.0f} CAD).")
            confidence_adjustment = +0.03

        # -- CPA check (from metrics) -------------------------------------
        cpa = metrics.get("cpa_cad")
        if cpa:
            cpa = float(cpa)
            if cpa > config.CPA_CAP_CAD:
                notes.append(f"CPA {cpa:.2f} CAD exceeds cap of {config.CPA_CAP_CAD} CAD.")
                flags.append(f"CPA_BREACH:{cpa:.2f}CAD")
                confidence_adjustment -= 0.10
            else:
                notes.append(f"CPA {cpa:.2f} CAD is within cap ({config.CPA_CAP_CAD} CAD).")

        # -- Financial deviation (from metrics) ---------------------------
        fin_dev = metrics.get("financial_deviation_pct")
        if fin_dev:
            fin_dev = float(fin_dev)
            if 1.0 <= fin_dev <= 20.0:
                notes.append(f"Financial deviation of {fin_dev:.1f}% detected -- negotiation band.")
                flags.append("FINANCIAL_DEVIATION")

        findings = "\n".join(notes) if notes else "No significant financial signals detected."

        return {
            "agent":                  self.name,
            "findings":               findings,
            "flags":                  flags,
            "max_amount_detected":    max_amount,
            "confidence_adjustment":  round(confidence_adjustment, 3),
        }
