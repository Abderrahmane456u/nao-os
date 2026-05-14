"""
NAO-OS — test_cases.py
=======================
Full test suite. Run with:  python test_cases.py
"""

import csv
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

# ── Setup path ────────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

import config
from core.decision_router import route, ROUTE_AUTO, ROUTE_REVIEW, ROUTE_ESCALATE
from core.nao_clone        import _stub_decision, _parse_json_response
from quality.quality_gate  import _std_dev, evaluate


# ═════════════════════════════════════════════════════════════════════════════
# 1. DECISION ROUTER TESTS
# ═════════════════════════════════════════════════════════════════════════════
class TestDecisionRouter(unittest.TestCase):

    def _payload(self, confidence, risk_level="LOW", flags=None):
        return {
            "decision":   "Test decision",
            "reasoning":  "Test reasoning",
            "confidence": confidence,
            "risk_level": risk_level,
            "flags":      flags or [],
        }

    # Boundary: exactly at AUTO threshold
    def test_auto_at_threshold(self):
        result = route(self._payload(config.AUTO_THRESHOLD))
        self.assertEqual(result["route"], ROUTE_AUTO)

    # Boundary: just above AUTO threshold
    def test_auto_above_threshold(self):
        result = route(self._payload(0.99))
        self.assertEqual(result["route"], ROUTE_AUTO)

    # Boundary: just below AUTO threshold — should be REVIEW
    def test_review_just_below_auto(self):
        result = route(self._payload(config.AUTO_THRESHOLD - 0.01))
        self.assertEqual(result["route"], ROUTE_REVIEW)

    # Boundary: exactly at REVIEW threshold
    def test_review_at_threshold(self):
        result = route(self._payload(config.REVIEW_THRESHOLD))
        self.assertEqual(result["route"], ROUTE_REVIEW)

    # Boundary: just below REVIEW threshold — ESCALATE
    def test_escalate_below_review(self):
        result = route(self._payload(config.REVIEW_THRESHOLD - 0.01))
        self.assertEqual(result["route"], ROUTE_ESCALATE)

    # Zero confidence → ESCALATE
    def test_escalate_zero_confidence(self):
        result = route(self._payload(0.0))
        self.assertEqual(result["route"], ROUTE_ESCALATE)

    # HIGH risk always → REVIEW (even with high confidence)
    def test_high_risk_forces_review(self):
        result = route(self._payload(0.99, risk_level="HIGH"))
        self.assertEqual(result["route"], ROUTE_REVIEW)

    # Legal flag → ESCALATE
    def test_escalate_on_legal_flag(self):
        result = route(self._payload(0.90, flags=["LEGAL_REVIEW_NEEDED"]))
        self.assertEqual(result["route"], ROUTE_ESCALATE)

    # Irreversible flag → ESCALATE
    def test_escalate_on_irreversible_flag(self):
        result = route(self._payload(0.88, flags=["IRREVERSIBLE_ACTION"]))
        self.assertEqual(result["route"], ROUTE_ESCALATE)

    # Result structure
    def test_result_has_required_keys(self):
        result = route(self._payload(0.90))
        self.assertIn("route",   result)
        self.assertIn("reason",  result)
        self.assertIn("payload", result)


# ═════════════════════════════════════════════════════════════════════════════
# 2. NAO CLONE TESTS
# ═════════════════════════════════════════════════════════════════════════════
class TestNaoClone(unittest.TestCase):

    def test_stub_returns_required_keys(self):
        result = _stub_decision("Test input question")
        for key in ("decision", "reasoning", "confidence", "risk_level", "assumptions", "flags"):
            self.assertIn(key, result)

    def test_stub_confidence_is_float(self):
        result = _stub_decision("Test")
        self.assertIsInstance(result["confidence"], float)

    def test_stub_confidence_in_range(self):
        result = _stub_decision("Test")
        self.assertGreaterEqual(result["confidence"], 0.0)
        self.assertLessEqual(result["confidence"], 1.0)

    def test_parse_json_plain(self):
        text = '{"decision": "X", "confidence": 0.9, "risk_level": "LOW", "reasoning": "r", "assumptions": [], "flags": []}'
        result = _parse_json_response(text)
        self.assertEqual(result["decision"], "X")

    def test_parse_json_with_fences(self):
        text = '```json\n{"decision": "Y", "confidence": 0.8, "risk_level": "LOW", "reasoning": "r", "assumptions": [], "flags": []}\n```'
        result = _parse_json_response(text)
        self.assertEqual(result["decision"], "Y")

    def test_parse_json_invalid_raises(self):
        with self.assertRaises(ValueError):
            _parse_json_response("This is not JSON at all.")


# ═════════════════════════════════════════════════════════════════════════════
# 3. MEMORY TESTS
# ═════════════════════════════════════════════════════════════════════════════
class TestMemory(unittest.TestCase):

    def test_log_creates_csv(self):
        from memory.memory import log_decision

        # Use a temp path
        original = config.DECISION_LOG_PATH
        temp_path = ROOT / "memory" / "_test_log.csv"
        config.DECISION_LOG_PATH = temp_path

        try:
            log_decision(
                input_text="Test input",
                decision_payload={"decision": "D", "reasoning": "R", "confidence": 0.9, "risk_level": "LOW"},
                routing_result={"route": "AUTO"},
                execution_result={"status": "EXECUTED"},
            )
            self.assertTrue(temp_path.exists())
            with open(temp_path) as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["routing"], "AUTO")
        finally:
            config.DECISION_LOG_PATH = original
            if temp_path.exists():
                temp_path.unlink()

    def test_state_default_structure(self):
        from memory.memory import _default_state
        state = _default_state()
        self.assertIn("total_decisions", state)
        self.assertIn("routing_counts", state)


# ═════════════════════════════════════════════════════════════════════════════
# 4. QUALITY GATE TESTS
# ═════════════════════════════════════════════════════════════════════════════
class TestQualityGate(unittest.TestCase):

    def test_std_dev_zero_for_uniform(self):
        result = _std_dev([0.9, 0.9, 0.9, 0.9])
        self.assertAlmostEqual(result, 0.0, places=5)

    def test_std_dev_nonzero_for_varied(self):
        result = _std_dev([0.5, 0.9, 0.3, 0.8])
        self.assertGreater(result, 0.0)

    def test_std_dev_single_value(self):
        result = _std_dev([0.7])
        self.assertEqual(result, 0.0)

    def test_evaluate_returns_error_on_empty_log(self):
        original = config.DECISION_LOG_PATH
        config.DECISION_LOG_PATH = ROOT / "memory" / "_nonexistent_test.csv"
        try:
            result = evaluate()
            self.assertIn("error", result)
        finally:
            config.DECISION_LOG_PATH = original


# ═════════════════════════════════════════════════════════════════════════════
# 5. INTEGRATION TESTS (stubs/mocks only)
# ═════════════════════════════════════════════════════════════════════════════
class TestIntegrationStubs(unittest.TestCase):

    def test_notion_skips_without_credentials(self):
        from integrations.notion_adapter import push_decision
        original = config.ENABLE_NOTION
        config.ENABLE_NOTION = False
        try:
            result = push_decision({"decision": "test", "confidence": 0.9})
            self.assertFalse(result)
        finally:
            config.ENABLE_NOTION = original

    def test_telegram_skips_without_credentials(self):
        from integrations.telegram_adapter import send_alert
        original = config.ENABLE_TELEGRAM
        config.ENABLE_TELEGRAM = False
        try:
            result = send_alert("test message")
            self.assertFalse(result)
        finally:
            config.ENABLE_TELEGRAM = original

    def test_openclaw_skips_without_credentials(self):
        from integrations.openclaw_adapter import send_result
        original = config.ENABLE_OPENCLAW
        config.ENABLE_OPENCLAW = False
        try:
            result = send_result({"decision": "test"})
            self.assertFalse(result)
        finally:
            config.ENABLE_OPENCLAW = original


# ═════════════════════════════════════════════════════════════════════════════
# 6. FULL PIPELINE INTEGRATION TEST
# ═════════════════════════════════════════════════════════════════════════════
class TestFullPipeline(unittest.TestCase):

    def test_pipeline_runs_end_to_end(self):
        from run import run_pipeline

        # Temporarily disable logging side effects
        original_log = config.DECISION_LOG_PATH
        config.DECISION_LOG_PATH = ROOT / "memory" / "_test_pipeline_log.csv"

        try:
            result = run_pipeline("Should we approve the test request?", verbose=False)
            self.assertIn("decision",  result)
            self.assertIn("routing",   result)
            self.assertIn("execution", result)
            self.assertIn(result["routing"]["route"], [ROUTE_AUTO, ROUTE_REVIEW, ROUTE_ESCALATE])
        finally:
            config.DECISION_LOG_PATH = original_log
            test_log = ROOT / "memory" / "_test_pipeline_log.csv"
            if test_log.exists():
                test_log.unlink()


# ═════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("\n[TEST] NAO-OS Test Suite\n" + "="*50)
    unittest.main(verbosity=2)
