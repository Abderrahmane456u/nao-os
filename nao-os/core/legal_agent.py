"""
NAO-OS -- core/legal_agent.py
==============================
Specialized agent: scans input for legal risk signals.
Detects terminations, contracts, compliance issues, and
irreversible actions that require legal review.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config


# Keywords that indicate legal exposure
LEGAL_TRIGGERS = [
    "terminat", "rescind", "cancel contract", "breach", "liable", "liability",
    "lawsuit", "sue", "court", "penalty", "fine", "compliance", "gdpr",
    "intellectual property", "copyright", "patent", "trademark",
    "non-disclosure", "nda", "exclusivity", "indemnif",
    "fire", "dismiss", "layoff", "redundan",
    "irreversible", "permanent", "delete data", "destroy",
]

IRREVERSIBLE_TRIGGERS = [
    "delete", "destroy", "permanent", "irreversible", "cannot undo",
    "terminate employee", "fire", "layoff",
]


class LegalAgent:
    name = "legal"

    def analyze(self, input_text: str, metrics: dict = None) -> dict:
        """
        Scan input for legal risk signals.
        Returns findings dict to be injected into brain context.
        """
        metrics = metrics or {}
        text    = input_text.lower()
        flags   = []
        notes   = []
        confidence_adjustment = 0.0

        # -- Legal keyword detection --------------------------------------
        triggered = [kw for kw in LEGAL_TRIGGERS if kw in text]
        if triggered:
            notes.append(
                f"Legal risk keywords detected: {triggered}. "
                "Legal review is recommended before proceeding."
            )
            flags.append("LEGAL_REVIEW_REQUIRED")
            confidence_adjustment -= 0.15

        # -- Irreversible action detection --------------------------------
        irreversible = [kw for kw in IRREVERSIBLE_TRIGGERS if kw in text]
        if irreversible:
            notes.append(
                f"Irreversible action detected: {irreversible}. "
                "This action cannot be undone — extra validation required."
            )
            flags.append("IRREVERSIBLE_ACTION")
            confidence_adjustment -= 0.10

        # -- Employment law flag ------------------------------------------
        hr_triggers = ["fire", "dismiss", "layoff", "terminate employee", "redundan"]
        if any(kw in text for kw in hr_triggers):
            notes.append(
                "HR termination detected. Employment law compliance check mandatory. "
                "Consult HR + legal before any action."
            )
            flags.append("HR_COMPLIANCE_CHECK")
            confidence_adjustment -= 0.10

        # -- Data / privacy flag ------------------------------------------
        data_triggers = ["gdpr", "personal data", "delete data", "data breach", "privacy"]
        if any(kw in text for kw in data_triggers):
            notes.append("Data privacy concern detected. GDPR / compliance review required.")
            flags.append("DATA_PRIVACY_RISK")
            confidence_adjustment -= 0.10

        if not notes:
            notes.append("No significant legal risk signals detected in this input.")

        return {
            "agent":                 self.name,
            "findings":              "\n".join(notes),
            "flags":                 flags,
            "legal_triggers_found":  triggered,
            "confidence_adjustment": round(confidence_adjustment, 3),
        }
