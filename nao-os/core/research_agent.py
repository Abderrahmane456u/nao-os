"""
NAO-OS -- core/research_agent.py
==================================
Specialized agent: looks up past decisions from decision_log.csv
to detect patterns, contradictions, and precedents.
Helps NAO avoid repeating past mistakes.
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config


class ResearchAgent:
    name = "research"

    def analyze(self, input_text: str, metrics: dict = None) -> dict:
        """
        Search decision_log.csv for similar past decisions.
        Returns findings dict to be injected into brain context.
        """
        metrics = metrics or {}
        flags   = []
        notes   = []
        confidence_adjustment = 0.0

        rows = self._load_log()
        if not rows:
            return {
                "agent":                 self.name,
                "findings":              "No past decisions found in memory — this is a first-time decision.",
                "flags":                 [],
                "similar_count":         0,
                "confidence_adjustment": 0.0,
            }

        # -- Find similar past decisions (keyword overlap) ----------------
        input_words = set(input_text.lower().split())
        similar     = []

        for row in rows:
            past_words = set((row.get("input", "") + " " + row.get("decision", "")).lower().split())
            overlap    = len(input_words & past_words)
            if overlap >= 3:  # at least 3 words in common
                similar.append({
                    "input":          row.get("input", "")[:80],
                    "routing":        row.get("routing", ""),
                    "confidence":     row.get("confidence", ""),
                    "human_override": row.get("human_override", "NO"),
                    "overlap":        overlap,
                })

        # Sort by overlap score (most similar first)
        similar = sorted(similar, key=lambda x: x["overlap"], reverse=True)[:3]

        if similar:
            notes.append(f"Found {len(similar)} similar past decision(s):")
            overrides = [s for s in similar if s["human_override"] == "YES"]

            for s in similar:
                mark = "OVERRIDDEN" if s["human_override"] == "YES" else "accepted"
                notes.append(
                    f"  - [{s['routing']}] conf={s['confidence']} [{mark}]: "
                    f"{s['input'][:60]}"
                )

            # Contradiction detection: was a similar decision overridden before?
            if overrides:
                notes.append(
                    f"WARNING: {len(overrides)} similar past decision(s) were overridden by a human. "
                    "NAO may be repeating a known mistake."
                )
                flags.append("CONTRADICTION_DETECTED")
                confidence_adjustment -= 0.10

            # Positive signal: all similar decisions were accepted
            elif len(similar) >= 2:
                notes.append("All similar past decisions were accepted without override — good precedent.")
                confidence_adjustment += 0.05
        else:
            notes.append("No similar past decisions found — treating as a new decision type.")

        return {
            "agent":                 self.name,
            "findings":              "\n".join(notes),
            "flags":                 flags,
            "similar_count":         len(similar),
            "confidence_adjustment": round(confidence_adjustment, 3),
        }

    def _load_log(self) -> list:
        if not config.DECISION_LOG_PATH.exists():
            return []
        try:
            with open(config.DECISION_LOG_PATH, newline="", encoding="utf-8") as f:
                return list(csv.DictReader(f))
        except Exception:
            return []
