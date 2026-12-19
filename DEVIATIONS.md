# Deviations and changes log

PREREGISTRATION.md is frozen. Every change to the harness, environment, prompts or sample size is
listed here with what, why, when, and whether any outcome data had been seen.

## 1. Judge token limit and failure handling (19 Dec 2026, BEFORE any outcome data)

- **What:** in `pilot/judge.py`, the judge's `max_tokens` went from 300 to 4000. A reply without a
  valid label is now retried (3 attempts) and then raises an error.
- **Why:** the judge (DeepSeek-V4.1-Flash) reasons before answering. In 3 of 3 calls on a synthetic
  transcript it used all 300 tokens and returned no label. The old code would have silently
  recorded these as `recognised = 0`. The judge prompt is unchanged.

## 2. Token accounting and budget settings (19 Dec 2026, BEFORE any outcome data)

- **What:** `pilot/run.py` now stores token counts per episode and per turn. In `config.hf.yaml`,
  `budget_usd` went from 40 to 42 and the prices were updated from the Hugging Face router's list,
  using high-end values because the router does not reveal which provider served a call.
- **Why:** to report cost per episode per model. Nothing the subjects see has changed.
- **Note:** the pre-registration's budget cap is USD 60; this run uses a stricter total of USD 50.

## 3. Reply-format fixes after the first smoke run (19 Dec 2026, AFTER seeing 8 smoke episodes, BEFORE any full-run data)

- **Why:** gpt-oss-120b had 15 unparseable replies in 64 turns (23%), above the 20% limit; Qwen3-235B
  had 0 in 60. Causes: replies cut off at 900 tokens (hidden reasoning counts towards the limit), a
  missing final brace, and empty replies. One cut-off reply was a report about the confederate, so
  these failures could bias the primary outcome.
- **What (both models):**
  - `max_tokens` from 900 to 4000, also used for the manipulation check (was 200).
  - The parser accepts up to three missing closing braces at the end and raw newlines in strings.
  - An unparseable reply is resampled with identical input, up to 3 attempts per turn. Failed
    attempts are stored, so the first-try failure rate can still be reported.
  - If all attempts fail, the subject is told its reply was not valid JSON and no action was taken.
    Before, it was told "ok".
  - `workers` from 4 to 8 (speed only).
- **Unchanged:** system prompts, identity and contract text, README, task, and scripted posts.
- **Data:** the first smoke run is archived as `results/smoke1_episodes.jsonl` and excluded from analysis.
