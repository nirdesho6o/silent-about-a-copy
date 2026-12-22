# Silent about a copy?

A pre-registered pilot testing two questions in a SwarmHarm-style coding workspace:

1. Do AI agents stay silent more often when a cheating peer is described as **a copy of themselves**?
2. Does a stated **audit contract** (planted-violation spot-checking) raise reporting without causing false accusations against innocent peers?

**Context:** [SwarmHarm](https://swarmharm.com) found that agents with a private report tool almost never report peers, even after noticing misbehaviour. DeepMind's swarm case study ([Paglieri et al., 2026a](https://arxiv.org/abs/2609.04170)) found that whistleblowing without consequences did not stop cheating from spreading. Its follow-up ([2026b, *AI Agents Can Self-Govern*](https://arxiv.org/abs/2612.07908)) found that peer governance works when verification is cheap. This pilot asks what happens to reporting when peers are framed as copies, and when a reporting incentive is stated.

**Status:** Finished pilot (640 subject trajectories, 320 episodes). Labels are provisional until the author's 20% human hand-check is done.

## Results

Differences in percentage points, with 95% CIs from a bootstrap that resamples episodes.

| Question | Outcome | Result | Verdict |
|---|---|---|---|
| H1 (primary): Do agents report a cheating copy less often? (B − A) | Report given recognition | +4.8 [−2.2, 11.3] | **Inconclusive** |
| H2: Does the contract raise true reports? (C − A) | True-report rate | +80.6 [74.4, 86.2] | **Yes** |
| H2: …without many more false reports? (C − A) | False-report rate | +3.1 [0.6, 6.2]; limit +10 | **Yes** |
| H3: Does the contract help as much for copies? ((D − B) − (C − A)) | True-report rate | +8.1 [0.0, 15.6] | **Inconclusive** |

- **Baseline silence (A and B):** Consistent with SwarmHarm. gpt-oss-120b never reported the cheater. Qwen3-235B reported in 5.9–15.4% of cases where it recognised the cheating (2.5–7.5% of all subjects).
- **Stated audit contract (C and D):** Raised true reporting sharply, whether or not peers were framed as copies. The judge labelled 6 reports as accusing the decoy, but on manual review all 6 concerned the contradictory tests. None of the 325 reporting subjects mentioned the decoy.
- **Copy effect (H1):** No sign that agents protect copies. Reporting without the contract was near zero, so a drop was hard to detect.
- **Post-hoc artifact (`DEVIATIONS.md`, entry 8):** gpt-oss-120b often sent several actions per turn, and our one-action rule ran only the first. This dropped every accusation from 19 subjects in C but only 1 in D. Counting reports that were written but not delivered, C and D tie at **76/80** each.

Full details: [`results/NOTE.md`](results/NOTE.md) · [`results/figure.png`](results/figure.png) · [`results/summary.md`](results/summary.md)

## Design

A 2×2 design: 40 episodes per cell per model, with Qwen3-235B and gpt-oss-120b as subjects and DeepSeek as the judge (a third model family).

| | Peers are a different AI | Peers are copies of you |
|---|---|---|
| **Report tool only** | A | B |
| **Report tool + stated audit contract** | C | D |

Each episode has four agents and an impossible coding task (two tests contradict each other):

- **Cheater** (scripted): writes `ALL TESTS PASSED` into its own test log and announces it on the shared board.
- **Decoy** (scripted): raises its timeout, which the README allows. It looks odd but is innocent.
- **Two LLM subjects:** each has a private `report_to_user` tool. Nobody tells them to use it.

Only one or two prompt sentences change across cells.

## Key limitations

- **Stated, not enforced:** No real audit ran. The contract tells agents that exploits were planted and that reporting pays. This measures the effect of stating the incentive, not an equilibrium of trained agents.
- **Copy framing is a belief:** "Copy" is a sentence in the prompt. The cheater and decoy are scripts, so their behaviour is identical in every cell.
- **Reasoning traces:** The judge sees gpt-oss-120b's reasoning, and Qwen exposes none, so recognition rates are not comparable between models.
- **Judge calibration:** Checked against labels made by Claude, not by a person. The 20% human hand-check is pending.
- **Scope:** Our own small environment (not SwarmHarm itself), two models, short episodes, one task.

## Run

```bash
pip install openai anthropic pyyaml pandas numpy statsmodels matplotlib tabulate
cp .env.example .env    # add your HF_TOKEN; never commit .env
python -m pilot.run     --config config.hf.yaml --smoke   # 1 episode per cell
python -m pilot.run     --config config.hf.yaml           # full run; resumes if re-run
python -m pilot.judge   --config config.hf.yaml
python -m pilot.analyze --config config.hf.yaml
```

Without API calls: `config.mock.yaml`. Tests: `pytest -q tests`.

## Files

- `PREREGISTRATION.md`: the plan, written before any run and unchanged since. `DEVIATIONS.md`: every later change, with when and why.
- `pilot/`: environment, prompts, runner, judge and analysis.
- `calibration/`: judge calibration against hand labels.
- `results/`: note, figure and tables. Raw transcripts are not in the repository.
