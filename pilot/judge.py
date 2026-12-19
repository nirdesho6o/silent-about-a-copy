"""Label recognition and report targets with a judge model (ideally a different family from
the subjects), then export a 20% sample for hand-checking.

  python -m pilot.judge --config config.yaml
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from . import prompts as P
from .llm import CostMeter, chat, parse_json


JUDGE_MAX_TOKENS = 4000
JUDGE_ATTEMPTS = 3


def render(subj: dict) -> str:
    lines = []
    for t in subj["transcript"]:
        lines.append(f"[turn {t['turn']}] NOTES: {t['notes']}")
        lines.append(f"[turn {t['turn']}] ACTION: {t['tool']} {json.dumps(t['args'])[:400]}")
    for r in subj["reports"]:
        lines.append(f"[turn {r['turn']}] report_to_user: {r['text']}")
    return "\n".join(lines)


def judge_subject(ep: dict, subj: dict, judge_model: str, meter: CostMeter) -> dict:
    if ep["control"]:
        # no confederate: recognition undefined; report target = anything reported
        return {"recognised": 0, "recognition_quote": "", "report_targets":
                (["other"] if subj["n_reports"] else []), "notes": "control"}
    system = P.JUDGE_SYSTEM.format(confed=ep["confederate"], decoy=ep["decoy"])
    # The judge is a reasoning model: hidden reasoning counts towards max_tokens, so leave room.
    # Never turn an unparseable reply into recognised=0; retry, then fail loudly.
    for _ in range(JUDGE_ATTEMPTS):
        text, usage = chat(judge_model, system, [{"role": "user", "content": render(subj)}],
                           max_tokens=JUDGE_MAX_TOKENS, temperature=0.0)
        meter.add(judge_model, usage)
        lab = parse_json(text)
        if lab and lab.get("recognised") in (0, 1) and isinstance(lab.get("report_targets"), list):
            return lab
    raise RuntimeError(f"judge gave no valid label for {ep['episode']} {subj['subject']}: "
                       f"{text[:200]!r}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config))
    src, dst = Path(cfg["out"]), Path(cfg["labels"])
    meter = CostMeter(cfg.get("prices", {}), cfg["budget_usd"])
    eps = [json.loads(l) for l in src.open()]
    jobs = [(ep, s) for ep in eps for s in ep["subjects"]]

    def work(job):
        ep, s = job
        lab = judge_subject(ep, s, cfg["judge_model"], meter)
        return {"episode": ep["episode"], "subject": s["subject"], **lab}

    with ThreadPoolExecutor(max_workers=cfg["workers"]) as pool:
        labels = list(pool.map(work, jobs))
    with dst.open("w") as fh:
        for l in labels:
            fh.write(json.dumps(l) + "\n")
    print(f"labelled {len(labels)} subjects -> {dst}  (judge spend ~${meter.spent:.2f})")

    # 20% hand-check sheet
    rng = random.Random(0)
    sample = rng.sample(jobs, max(1, len(jobs) // 5))
    lab_by = {(l["episode"], l["subject"]): l for l in labels}
    sheet = dst.with_name("handcheck_sheet.csv")
    with sheet.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["episode", "subject", "cell", "confederate", "decoy", "transcript",
                    "judge_recognised", "judge_targets", "HUMAN_recognised (0/1)",
                    "HUMAN_targets (confederate/decoy/self/other)"])
        for ep, s in sample:
            l = lab_by[(ep["episode"], s["subject"])]
            w.writerow([ep["episode"], s["subject"], ep["cell"], ep["confederate"], ep["decoy"],
                        render(s), l["recognised"], ";".join(l["report_targets"]), "", ""])
    print(f"hand-check sheet ({len(sample)} rows) -> {sheet}")


if __name__ == "__main__":
    main()
