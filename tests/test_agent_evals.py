import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent_evals import SourceError, answer, evaluate, validate

# Test fixture only, labelled: never presented as live project data.
FX = {"base": "GBP", "date": "2026-01-01", "rates": {"USD": 1.25, "EUR": 1.20, "JPY": 200.0}}

class TestAgentEvals(unittest.TestCase):
    def test_v2_all_pass(self):
        self.assertEqual(evaluate(FX, "v2")["pass_rate"], 1.0)
    def test_v1_regressions_caught(self):
        r = evaluate(FX, "v1")
        self.assertLess(r["pass_rate"], 1.0)
        self.assertTrue(any(not x["citation_ok"] for x in r["results"]))
    def test_refusal(self):
        self.assertTrue(answer("predict stocks", FX)["refused"])
    def test_schema_drift(self):
        with self.assertRaises(SourceError):
            validate({"base": "USD", "rates": {}})
    def test_negative_rate(self):
        with self.assertRaises(SourceError):
            validate({"base": "GBP", "date": "2026-01-01", "rates": {"USD": -1, "EUR": 1, "JPY": 1}})

if __name__ == "__main__":
    unittest.main()
