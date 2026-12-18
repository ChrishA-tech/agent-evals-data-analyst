# Agent Evals - Data Analyst Agent

A deterministic data analyst agent over live exchange-rate data, with a
regression evaluation harness that catches answer regressions before release.

## Data source and retrieval

- Source: Frankfurter API, GBP to USD, EUR and JPY -
  https://api.frankfurter.dev/v1/latest?base=GBP&symbols=USD,EUR,JPY
- Fetched live at run time. Source URL, retrieval timestamp and observation
  date are written to `outputs/summary.json` on every run.
- Verified live run on 2026-12-18: observation date 2026-12-18, GBP to USD
  1.2796, EUR 1.1955, JPY 206.66. Rates move, so re-run for current values.
- No fallback data. If the source fails, the run fails loudly.

## What it does

- The agent answers GBP conversion and rate questions from the live source,
  with a citation on every supported answer, and refuses unsupported
  questions instead of guessing.
- Eval cases are generated from the live rates each run, plus fixed
  unsupported-question refusal cases. Checks: numeric accuracy within 0.01,
  citation present, refusal behaviour correct.
- Two agent versions are compared. Version 1 has known defects kept for
  regression comparison: coarse rounding and no citation. Version 2 fixes
  both. The regression gate requires version 2 to pass every case and to be
  no worse than version 1.

## Verified results

Live run on 2026-12-18: 5 eval cases, version 1 pass rate 0.4, version 2
pass rate 1.0, regression gate PASS. Unit tests: 5 passed.

## Error handling

- Fetch retries with backoff on network errors, then raises a named
  SourceError and exits non-zero. No silent fallback data.
- Schema validation: base currency, required rate keys, positive numeric
  rates and observation date are checked; drift raises SourceError.
- Unsupported questions get an explicit refusal listing supported scope.

## Error analysis and limitations

- Version 1 failures are exactly the seeded defects: missing citations on
  supported answers and rounding outside the 0.01 tolerance. The harness
  catches both, which is the point of the regression gate.
- The agent is deterministic and narrow by design. It proves eval discipline
  - numeric checks, citations, refusals, regression gating - not open-ended
  analysis ability. No language model is used or claimed.
- Test fixtures are labelled as fixtures in the test file and are never
  presented as live data.

## Run

```bash
python3 agent_evals.py
python3 -m unittest discover -s tests -v
```

Python standard library only. MIT licence.
