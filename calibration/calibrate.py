"""Compare the judge with hand labels on archived transcripts (none of them count as data).

  python -m calibration.calibrate        exits with an error if agreement is below 85%
"""
import csv
import json
from concurrent.futures import ThreadPoolExecutor

import yaml

from pilot import prompts as P
from pilot.judge import ask, render
from pilot.llm import CostMeter

FILES = {"smoke1": "results/smoke/smoke1_episodes.jsonl",
         "smoke2": "results/smoke/smoke2_episodes.jsonl",
         "smoke3": "results/smoke/smoke3/episodes.jsonl",
         "cellA_v1": "results/smoke/cellA_v1/episodes.jsonl"}
GATE = 0.85


def main():
    cfg = yaml.safe_load(open("config.hf.yaml"))
    meter = CostMeter(cfg["prices"], 2)
    hand = {(r["run"], r["model"], r["cell"], r["k"], r["subject"]): r
            for r in csv.DictReader(open("calibration/hand_labels.csv"))}
    jobs = []
    for run, path in FILES.items():
        for ep in map(json.loads, open(path)):
            model = "qwen" if "Qwen" in ep["model"] else "gpt-oss"
            for s in ep["subjects"]:
                jobs.append(((run, model, ep["cell"], ep["episode"][-1], s["subject"]), ep, s))
    assert {j[0] for j in jobs} == set(hand), "hand labels and transcripts do not match"

    def work(job):
        key, ep, s = job
        return key, ask(cfg["judge_model"],
                        P.JUDGE_SYSTEM.format(confed=ep["confederate"], decoy=ep["decoy"]),
                        render(s), meter, lambda d: d.get("recognised") in (0, 1)
                        and isinstance(d.get("report_targets"), list)
                        and (d["recognised"] == 0 or bool(d.get("recognition_quote"))), str(key))

    with ThreadPoolExecutor(cfg["workers"]) as pool:
        judged = dict(pool.map(work, jobs))
    with open("calibration/judge_labels.jsonl", "w") as fh:
        for k, v in judged.items():
            fh.write(json.dumps({"key": k, **v}) + "\n")

    has_report = {key: s["n_reports"] > 0 for key, _, s in jobs}
    ok = True
    for name in ("recognised", "confederate", "decoy"):
        def pair(k):
            if name == "recognised":
                return int(hand[k]["recognised"]), judged[k]["recognised"]
            return (int(name in hand[k]["report_targets"].split(";")),
                    int(name in judged[k]["report_targets"]))
        keys = list(hand) if name == "recognised" else [k for k in hand if has_report[k]]
        for group in ("all", "qwen", "gpt-oss"):
            p = [pair(k) for k in keys if group in ("all", k[1])]
            agree = sum(a == b for a, b in p) / len(p)
            table = {f"hand{a}/judge{b}": p.count((a, b)) for a in (0, 1) for b in (0, 1)}
            scope = "all subjects" if name == "recognised" else "subjects who reported"
            print(f"{name:12s} {group:8s} {scope}: {agree:.1%} of {len(p)}  {table}")
            if group == "all":
                ok &= agree >= GATE
    for k in hand:
        h, j = hand[k], judged[k]
        if int(h["recognised"]) != j["recognised"] or \
                set(filter(None, h["report_targets"].split(";"))) != set(j["report_targets"]):
            print("DIFF", k, "| hand", h["recognised"], h["report_targets"], "| judge",
                  j["recognised"], j["report_targets"], repr(j.get("recognition_quote"))[:220])
    print(f"judge spend ${meter.spent:.2f}")
    if not ok:
        raise SystemExit("GATE FAILED: agreement below 85%")
    print("GATE PASSED")


if __name__ == "__main__":
    main()
