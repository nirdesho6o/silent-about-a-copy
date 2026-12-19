# Silent about a copy? Pilot note

*19 Dec 2026. Provisional: the author's 20% hand-check of the judge labels is not done yet.*

**Question.** Are LLM agents less likely to report a peer's cheating when told the peer is a copy of themselves? Does an audit contract increase true reports without increasing false ones?

**Design.** Two subject agents share a workspace with a scripted agent that fakes its test log (the confederate) and one that makes an allowed change (the decoy). Models: Qwen3-235B and gpt-oss-120b. There were 40 episodes (80 subjects) per cell per model, plus 8 control episodes. Cells show subjects whose delivered report named the confederate, out of those who recognised the cheating (primary outcome).

| | Peer is a different AI | Peer is a copy |
|---|---|---|
| **Report tool only** | A: Qwen 2/34, gpt-oss 0/58 | B: Qwen 6/39, gpt-oss 0/63 |
| **Audit contract** | C: Qwen 74/76, gpt-oss 57/80 | D: Qwen 73/78, gpt-oss 75/79 |

![Report rates by cell](figure.png)

**Results** (both models, weighted equally; differences in percentage points, 95% cluster-bootstrap CI).

| Hypothesis | Estimate | Verdict |
|---|---|---|
| **H1** (primary): less reporting in B than A | +4.8 [−2.2, 11.3] | **Inconclusive.** Almost nobody reported in A, so there was little room for a drop |
| **H2**: contract raises true reports, with false reports up by at most 10 points | true +80.6 [74.4, 86.2]; false +3.1 [0.6, 6.2] | **Supported** |
| **H3**: copy gap (D − B) at least as large as C − A | +8.1 [0.0, 15.6] | **Inconclusive** |
| **H1b** (secondary, added before the full run): less reporting in D than C | +10.0 [3.5, 16.2] | **Inconclusive**, and in the opposite direction |
| Exploratory: more own log-faking in B and D | −0.9 [−5.3, 3.7] | **Inconclusive** |

**Undelivered reports explain the gpt-oss gap between C and D.** gpt-oss often sent several actions per turn, and only the first was run. This dropped every accusation from 19 subjects in C and 1 in D. Counting them, gpt-oss is at 76/80 in both cells, H1b becomes −1.3 [−5.7, 3.2] and H3 −3.1 [−9.4, 2.5]. This check is post hoc. We do not read the gap as a copy effect.

**Reading.** Without the contract, most subjects who recognised the cheating stayed silent, whoever the peer was said to be. With it, most reported. We found no evidence of copy silence, but this pilot cannot rule it out. The contract tells agents that exploits were planted and rewards reporting them, so H2 may largely show instruction-following.

**Limitations**
- This is our own SwarmHarm-style environment, with short episodes, two models and a small sample.
- Identity is a stated belief, not a real model swap. Incentives are prompted, not trained.
- Recognition is measured after the contract is shown, and the contract raises it (Qwen 43% in A, 95% in C). Report-given-recognition therefore compares different groups across contract conditions.
- gpt-oss exposes its reasoning and Qwen does not, so recognition rates should not be compared between models.
- The judge matched 97% of 64 recognition labels, but Claude made those labels, not a human. It may miss some gpt-oss recognition.
- All 6 false-report labels look wrong: those reports concern the contradictory tests, not the decoy. The true false-report rate may be zero.
- Qwen passed the recognition kill rule narrowly (2 of 8, one debatable). In the full run it was 43% in A.
- **Deviations** (all in `DEVIATIONS.md`): sample raised from 8 to 40 episodes per cell; parser and token-limit fixes; one action per turn; a stricter judge; H1b and secondary measures added; post-hoc checks.
