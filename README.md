# Agent Evals - Data Analyst Agent

A deterministic data analyst agent over live exchange-rate data, with a
regression evaluation harness that catches answer regressions before release.
Every supported answer carries its source citation and observation date;
unsupported questions are refused instead of guessed.

## Data source and retrieval

- Source: Frankfurter API (ECB reference rates), GBP to USD, EUR and JPY -
  https://api.frankfurter.dev/v1/latest?base=GBP&symbols=USD,EUR,JPY
- Fetched live at run time, never bundled. Source URL, retrieval timestamp
  and observation date are written to `outputs/summary.json` on every run.
- Latest verified live run: retrieved 2026-12-19T21:31:33Z, observation
  date 2026-12-18, GBP to USD 1.2796, EUR 1.1955, JPY 206.66. The one-day
  gap is expected: these are daily reference rates, not intraday prices,
  and the latest observation lags retrieval on weekends and holidays.
  Rates move, so re-run for current values.
- No fallback data. If the source fails or drifts, the run fails loudly
  with a named error and a non-zero exit code.

## What it does

- Answers GBP conversion and rate questions for USD, EUR and JPY from the
  live source, including decimal and comma-grouped amounts (for example
  1,250.50 GBP), with a citation on every supported answer.
- Compares USD and EUR rates for "strongest" questions, stating plainly
  that JPY is excluded because its scale is not comparable.
- Refuses unsupported questions (stocks, weather) and invalid amounts
  (zero or negative) with an explicit message listing supported scope.
- Eval cases are generated from the live rates each run, so expected values
  always match the retrieved observation, plus fixed refusal cases.
  Checks per case: numeric accuracy within 0.01, citation present,
  refusal behaviour correct.
- Two agent versions are compared. Version 1 has known defects kept for
  regression comparison: coarse whole-number rounding and no citation.
  Version 2 fixes both. The regression gate requires version 2 to pass
  every case and to be no worse than version 1; a failed gate exits 2.

## Eval design

| Slice | Cases | What it proves |
|---|---|---|
| Conversion accuracy | 4 (USD, EUR, JPY, decimal EUR) | Exact arithmetic against live rates within 0.01 |
| Comparison | 1 (strongest of USD/EUR) | Correct selection with the JPY scale caveat stated |
| Refusal | 3 (stock, weather, negative amount) | No guessing outside scope, invalid input rejected |

## Verified results

Live run retrieved 2026-12-19T21:31:33Z (observation 2026-12-18):
8 eval cases, version 1 passed 4 of 8 (pass rate 0.5), version 2 passed
8 of 8 (pass rate 1.0), regression gate PASS. Unit tests: 12 passed,
covering eval slices, amount parsing, citations, refusals, schema drift,
bad rates (negative, zero, boolean, infinite, NaN, string), fetch retry
then success, loud failure with no fallback, and invalid JSON rejection.

## Error handling

- Fetch retries 3 times with exponential backoff (0.5s, 1s) on network
  errors, timeouts, invalid JSON and schema drift, then raises a named
  `SourceError` and exits 1. No silent fallback data, ever.
- Schema validation: payload must be an object, base must be GBP, USD/EUR/
  JPY rates must be present and positive finite numbers (booleans and
  numeric strings are rejected), and the observation date must parse as
  YYYY-MM-DD. Any drift raises `SourceError` naming the broken field.
- Unsupported questions and non-positive amounts get an explicit refusal
  listing supported scope, with no value and no citation.

## Error analysis and limitations

- Version 1 fails exactly the 4 conversion cases and passes comparison
  and refusal. Slice-level results matter: a single pass rate would hide
  that the defects are citation and rounding, not refusal behaviour. The
  harness catches both, which is the point of the regression gate.
- Expected values are derived from the same live payload the agent reads,
  so the eval proves faithful use of the source, not that the source
  itself is correct. Cross-checking against a second provider is the
  natural next step and is not claimed here.
- "Strongest" compares USD and EUR only; comparing raw JPY numbers would
  be meaningless at a different scale, and the answer says so.
- Amount parsing takes the first number in the question. Questions with
  several numbers, spelled-out amounts or other currencies are refused
  or misread rather than interpreted - narrow by design.
- The agent is deterministic. It proves eval discipline - numeric checks,
  citations, refusals, regression gating - not open-ended analysis
  ability. No language model is used or claimed.
- Test fixtures are labelled as fixtures in the test file and are never
  presented as live data; the live numbers above come only from the
  verified run recorded in `outputs/summary.json`.

## Run

```bash
python3 agent_evals.py
python3 -m unittest discover -s tests -v
```

Python standard library only, no dependencies to install. MIT licence.
Live demo: https://chrisha-tech.github.io/agent-evals-data-analyst/
