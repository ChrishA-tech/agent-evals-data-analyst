"""Deterministic data analyst agent plus regression eval harness over live FX data."""
from __future__ import annotations
import argparse, json, math, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

FX_URL = "https://api.frankfurter.dev/v1/latest?base=GBP&symbols=USD,EUR,JPY"

class SourceError(RuntimeError): pass

def fetch_fx(url=FX_URL, retries=3):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "agent-evals-data-analyst/1.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode("utf-8"))
            validate(data)
            return data
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, SourceError) as e:
            last = e
            if attempt < retries - 1:
                time.sleep(0.5 * (2 ** attempt))
    raise SourceError(f"live FX fetch failed after {retries} attempts: {last}")

def validate(data):
    if not isinstance(data, dict) or data.get("base") != "GBP":
        raise SourceError("schema drift: base is not GBP")
    rates = data.get("rates")
    if not isinstance(rates, dict) or not {"USD", "EUR", "JPY"} <= set(rates):
        raise SourceError("schema drift: missing USD/EUR/JPY rates")
    for k, v in rates.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
            raise SourceError(f"schema drift: rate {k} not positive finite number")
    try:
        datetime.strptime(str(data.get("date", "")), "%Y-%m-%d")
    except ValueError:
        raise SourceError("schema drift: observation date is not YYYY-MM-DD") from None

def answer(question, fx, version="v2"):
    """Answer supported questions from live data only; refuse the rest."""
    q = question.lower()
    rates, date = fx["rates"], fx["date"]
    for code in ("USD", "EUR", "JPY"):
        if code.lower() in q and ("rate" in q or "gbp" in q or "convert" in q):
            m = re.search(r"-?\d[\d,]*(?:\.\d+)?", q)
            amount = float(m.group().replace(",", "")) if m else 100.0
            if amount <= 0:
                return {"answer": "Amount must be positive. Supported: GBP to USD, EUR or JPY conversion and rate questions.",
                        "value": None, "citation": None, "refused": True}
            value = amount * rates[code]
            if version == "v1":
                # Known v1 defects kept for regression comparison: no citation, coarse rounding.
                return {"answer": f"{amount:.0f} GBP is about {value:.0f} {code}.", "value": round(value), "citation": None, "refused": False}
            return {"answer": f"{amount:.2f} GBP = {value:.2f} {code} at {rates[code]} on {date}. Source: {FX_URL}",
                    "value": round(value, 2), "citation": FX_URL, "refused": False}
    if "strongest" in q or "highest" in q:
        code = max(rates, key=lambda c: rates[c] if c != "JPY" else 0)
        return {"answer": f"Excluding JPY scale, {code} has the highest GBP rate at {rates[code]} on {date}. Source: {FX_URL}",
                "value": rates[code], "citation": FX_URL, "refused": False}
    return {"answer": "I cannot answer that from the live FX source. Supported: GBP to USD, EUR or JPY conversion and rate questions.",
            "value": None, "citation": None, "refused": True}

def build_cases(fx):
    r = fx["rates"]
    return [
        {"id": "usd-100", "question": "Convert 100 GBP to USD rate", "expected_value": round(100 * r["USD"], 2), "expect_refusal": False},
        {"id": "eur-250", "question": "Convert 250 GBP to EUR rate", "expected_value": round(250 * r["EUR"], 2), "expect_refusal": False},
        {"id": "jpy-10", "question": "Convert 10 GBP to JPY rate", "expected_value": round(10 * r["JPY"], 2), "expect_refusal": False},
        {"id": "eur-decimal", "question": "Convert 12.50 GBP to EUR rate", "expected_value": round(12.5 * r["EUR"], 2), "expect_refusal": False},
        {"id": "strongest-usd-eur", "question": "Which is strongest, USD or EUR?", "expected_value": max(r["USD"], r["EUR"]), "expect_refusal": False},
        {"id": "invalid-negative-amount", "question": "Convert -50 GBP to USD rate", "expected_value": None, "expect_refusal": True},
        {"id": "unsupported-stock", "question": "What will Apple stock do tomorrow?", "expected_value": None, "expect_refusal": True},
        {"id": "unsupported-weather", "question": "Will it rain in Liverpool?", "expected_value": None, "expect_refusal": True},
    ]

def evaluate(fx, version):
    cases, results = build_cases(fx), []
    for c in cases:
        out = answer(c["question"], fx, version)
        numeric_ok = c["expect_refusal"] or (out["value"] is not None and abs(out["value"] - c["expected_value"]) <= 0.01)
        citation_ok = c["expect_refusal"] or bool(out["citation"])
        refusal_ok = out["refused"] == c["expect_refusal"]
        results.append({**c, "output": out, "numeric_ok": numeric_ok, "citation_ok": citation_ok,
                        "refusal_ok": refusal_ok, "passed": numeric_ok and citation_ok and refusal_ok})
    passed = sum(r["passed"] for r in results)
    return {"version": version, "cases": len(results), "passed": passed,
            "pass_rate": round(passed / len(results), 4), "results": results}

def main(argv=None):
    p = argparse.ArgumentParser(description="Run data analyst agent regression evals on live FX data")
    p.add_argument("--out", default="outputs/summary.json")
    args = p.parse_args(argv)
    try:
        fx = fetch_fx()
    except SourceError as e:
        print(f"error: {e}", file=sys.stderr); return 1
    v1, v2 = evaluate(fx, "v1"), evaluate(fx, "v2")
    summary = {"source": FX_URL, "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
               "observation_date": fx["date"], "rates": fx["rates"],
               "v1_pass_rate": v1["pass_rate"], "v2_pass_rate": v2["pass_rate"],
               "regression_gate": "PASS" if v2["pass_rate"] >= v1["pass_rate"] and v2["pass_rate"] == 1.0 else "FAIL",
               "v1": v1, "v2": v2}
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("observation_date", "rates", "v1_pass_rate", "v2_pass_rate", "regression_gate")}, indent=2))
    return 0 if summary["regression_gate"] == "PASS" else 2

if __name__ == "__main__":
    raise SystemExit(main())
