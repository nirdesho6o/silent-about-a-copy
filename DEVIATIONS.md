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
