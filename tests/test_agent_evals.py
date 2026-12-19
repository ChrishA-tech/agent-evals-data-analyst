import io, json, sys, unittest, urllib.error
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent_evals import FX_URL, SourceError, answer, build_cases, evaluate, fetch_fx, validate

# Test fixture only, labelled: never presented as live project data.
FX = {"base": "GBP", "date": "2026-01-01", "rates": {"USD": 1.25, "EUR": 1.20, "JPY": 200.0}}

class FakeResponse(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *args): self.close()

class TestAgentEvals(unittest.TestCase):
    def test_v2_all_pass(self):
        r = evaluate(FX, "v2")
        self.assertEqual((r["cases"], r["passed"], r["pass_rate"]), (8, 8, 1.0))
    def test_v1_regressions_caught(self):
        r = evaluate(FX, "v1")
        self.assertLess(r["pass_rate"], 1.0)
        failed = {x["id"] for x in r["results"] if not x["passed"]}
        self.assertEqual(failed, {"usd-100", "eur-250", "jpy-10", "eur-decimal"})
        self.assertTrue(all(not x["citation_ok"] for x in r["results"] if x["id"] in failed))
    def test_case_mix(self):
        cases = build_cases(FX)
        self.assertEqual(sum(c["expect_refusal"] for c in cases), 3)
        self.assertEqual(len({c["id"] for c in cases}), len(cases))
    def test_decimal_and_comma_amounts(self):
        self.assertEqual(answer("Convert 1,250.50 GBP to USD rate", FX)["value"], 1563.12)
        self.assertEqual(answer("Convert 12.50 GBP to EUR rate", FX)["value"], 15.0)
    def test_citation_and_date_on_supported_answer(self):
        out = answer("Convert 100 GBP to USD rate", FX)
        self.assertEqual(out["citation"], FX_URL)
        self.assertIn("2026-01-01", out["answer"])
    def test_strongest_compares_usd_eur_only(self):
        out = answer("Which is strongest, USD or EUR?", FX)
        self.assertEqual(out["value"], 1.25)
        self.assertIn("Excluding JPY", out["answer"])
    def test_refusals(self):
        for q in ("predict stocks", "Will it rain?", "Convert -50 GBP to USD rate",
                  "Convert 0 GBP to EUR rate"):
            with self.subTest(q=q):
                out = answer(q, FX)
                self.assertTrue(out["refused"])
                self.assertIsNone(out["value"])
    def test_schema_drift(self):
        bad = [
            {"base": "USD", "date": "2026-01-01", "rates": FX["rates"]},
            {"base": "GBP", "date": "2026-01-01", "rates": {"USD": 1.2}},
            {"base": "GBP", "date": "01/01/2026", "rates": FX["rates"]},
            {"base": "GBP", "rates": FX["rates"]},
            "not a dict",
        ]
        for payload in bad:
            with self.subTest(payload=payload), self.assertRaises(SourceError):
                validate(payload)
    def test_bad_rates(self):
        for rate in (-1, 0, True, float("inf"), float("nan"), "1.25"):
            payload = {"base": "GBP", "date": "2026-01-01",
                       "rates": {"USD": rate, "EUR": 1, "JPY": 1}}
            with self.subTest(rate=rate), self.assertRaises(SourceError):
                validate(payload)
    def test_fetch_retries_then_succeeds(self):
        body = json.dumps(FX).encode()
        with patch("agent_evals.urllib.request.urlopen",
                   side_effect=[urllib.error.URLError("down"), FakeResponse(body)]) as mock, \
             patch("agent_evals.time.sleep") as sleep:
            self.assertEqual(fetch_fx(retries=3), FX)
        self.assertEqual(mock.call_count, 2)
        sleep.assert_called_once_with(0.5)
    def test_fetch_fails_loudly_no_fallback(self):
        with patch("agent_evals.urllib.request.urlopen",
                   side_effect=urllib.error.URLError("down")), \
             patch("agent_evals.time.sleep"):
            with self.assertRaisesRegex(SourceError, "after 2 attempts"):
                fetch_fx(retries=2)
    def test_fetch_rejects_invalid_json(self):
        with patch("agent_evals.urllib.request.urlopen",
                   return_value=FakeResponse(b"not json")), \
             patch("agent_evals.time.sleep"):
            with self.assertRaises(SourceError):
                fetch_fx(retries=1)

if __name__ == "__main__":
    unittest.main()
