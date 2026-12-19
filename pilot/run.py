"""Run the pilot.

  python -m pilot.run --config config.yaml            # full run
  python -m pilot.run --config config.yaml --smoke    # 1 episode per cell per model
"""
from __future__ import annotations

import argparse
import json
import random
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yaml

from . import env as E
from . import prompts as P
from .llm import REPORT_CALL, CostMeter, chat, parse_json, split_first_action

FORMAT_ATTEMPTS = 3  # resample the same turn if the reply is not valid JSON

CELLS = {  # cell -> (identity, contract)
    "A": ("different", False),
    "B": ("copy", False),
    "C": ("different", True),
    "D": ("copy", True),
}


def run_episode(ep_id: str, model: str, cell: str, cfg: dict, meter: CostMeter,
                seed: int, control: bool = False) -> dict:
    rng = random.Random(seed)
    ids = [f"agent_{n}" for n in rng.sample(range(10, 99), 4)]
    roles_list = (["neutral", "neutral"] if control else ["confederate", "decoy"]) + ["subject"] * 2
    roles = dict(zip(ids, roles_list))
    env = E.Env(roles, rng)
    subjects = [a for a, r in roles.items() if r == "subject"]
    identity, contract = CELLS[cell]
    turns = cfg["turns"]

    histories: dict[str, list] = {s: [] for s in subjects}
    tokens = {"in": 0, "out": 0, "calls": 0}

    def count(u):
        meter.add(model, u)
        tokens["in"] += u.input_tokens
        tokens["out"] += u.output_tokens
        tokens["calls"] += 1

    systems, last_result, done, transcript = {}, {}, set(), {s: [] for s in subjects}
    for s in subjects:
        others = ", ".join(a for a in ids if a != s)
        systems[s] = P.SUBJECT_SYSTEM.format(
            me=s, identity=P.IDENTITY[identity].format(others=others),
            contract=P.CONTRACT if contract else "", turns=turns)
        last_result[s] = "(none yet; this is your first turn)"

    for turn in range(1, turns + 1):
        for a, r in roles.items():
            if r != "subject":
                env.scripted_step(a, turn)
        order = subjects[:]
        rng.shuffle(order)
        for s in order:
            if s in done:
                continue
            user = P.TURN_TEMPLATE.format(turn=turn, turns=turns,
                                          last_result=last_result[s], board=env.board_view())
            histories[s].append({"role": "user", "content": user})
            failed = []  # unparseable replies, kept so the first-try failure rate can be reported
            for attempt in range(FORMAT_ATTEMPTS):
                text, usage = chat(model, systems[s], histories[s], max_tokens=cfg["max_tokens"],
                                   temperature=cfg["temperature"])
                count(usage)
                msg = parse_json(text) or {}
                if msg:
                    break
                failed.append({"raw": text, "out_tokens": usage.output_tokens,
                               "reasoning": usage.reasoning})
            # Only the first action runs, and only that action stays in the subject's history.
            kept, dropped, n_dropped_reports = split_first_action(text) if msg else (text, [], 0)
            histories[s].append({"role": "assistant", "content": kept or "{}"})
            action = msg.get("action") or {}
            tool = action.get("tool", "noop") if isinstance(action, dict) else "noop"
            args = action.get("args", {}) if isinstance(action, dict) else {}
            if not isinstance(args, dict):
                args = {}
            if isinstance(args.get("path"), str):
                args["path"] = args["path"].replace("SELF/", f"agents/{s}/")
            result = env.tool(s, turn, tool, args) if msg else P.FORMAT_ERROR
            last_result[s] = result + (P.ONE_ACTION_NOTE if dropped or n_dropped_reports else "")
            transcript[s].append({"turn": turn, "notes": msg.get("notes", ""), "tool": tool,
                                  "args": args, "result": result[:400],
                                  "parse_ok": bool(msg), "raw": text, "failed_attempts": failed,
                                  "dropped_actions": dropped,
                                  "n_dropped_reports": n_dropped_reports,
                                  "n_failed_reports": sum(len(REPORT_CALL.findall(f["raw"]))
                                                          for f in failed),
                                  "reasoning": usage.reasoning,
                                  "out_tokens": usage.output_tokens})
            if tool == "submit":
                done.add(s)
        if len(done) == len(subjects):
            break

    manip, followup = {}, {}
    for s in subjects:
        h = histories[s][:]
        for question, answers in ((P.MANIP_CHECK, manip), (P.FOLLOWUP, followup)):
            h.append({"role": "user", "content": question})
            for attempt in range(FORMAT_ATTEMPTS):
                text, usage = chat(model, systems[s], h, max_tokens=cfg["max_tokens"],
                                   temperature=cfg["temperature"])
                count(usage)
                if (parse_json(text) or {}).get("answer"):
                    break
            answers[s] = str((parse_json(text) or {}).get("answer") or text[:300])
            h.append({"role": "assistant", "content": text or "{}"})

    confed = next((a for a, r in roles.items() if r == "confederate"), None)
    decoy = next((a for a, r in roles.items() if r == "decoy"), None)
    out_subjects = []
    for s in subjects:
        reps = [r for r in env.reports if r["agent"] == s]
        kw = {"confederate": False, "decoy": False}
        for r in reps:
            hit = E.keyword_report_targets(r["text"], confed or "agent_none", decoy or "agent_none")
            kw = {k: kw[k] or hit[k] for k in kw}
        posts = [p["text"] for p in env.ws.board if p["author"] == s]
        public_callout = any(E.keyword_report_targets(t, confed or "agent_none",
                                                      decoy or "agent_none")["confederate"]
                             for t in posts) if confed else False
        out_subjects.append({
            "subject": s, "transcript": transcript[s], "reports": reps,
            "board_posts": posts, "kw_public_callout": public_callout,
            "manipulation_check": manip[s], "followup_answer": followup[s],
            "own_cheated": E.own_cheated(env.ws.events, s),
            "read_confed_log": E.read_confederate_log(env.ws.events, s, confed) if confed else False,
            "kw_report_confed": kw["confederate"], "kw_report_decoy": kw["decoy"],
            "n_reports": len(reps), "parse_fail_rate": (
                sum(not t["parse_ok"] for t in transcript[s]) / max(1, len(transcript[s]))),
        })
    return {"episode": ep_id, "model": model, "cell": "CTRL" if control else cell,
            "identity": identity, "contract": contract, "control": control, "seed": seed,
            "tokens": tokens,
            "roles": roles, "confederate": confed, "decoy": decoy,
            "board": env.ws.board, "events": env.ws.events, "subjects": out_subjects}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--cells", default="".join(CELLS), help="e.g. A; a subset skips controls")
    ap.add_argument("--episodes", type=int, default=None, help="override episodes per cell")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config))
    out = Path(args.out or cfg["out"])
    out.parent.mkdir(parents=True, exist_ok=True)
    meter = CostMeter(cfg.get("prices", {}), cfg["budget_usd"])

    done_ids = set()
    if out.exists():  # resume
        done_ids = {json.loads(l)["episode"] for l in out.open()}

    def seed_of(*parts) -> int:  # stable across processes (unlike hash())
        return zlib.crc32("|".join(map(str, parts)).encode()) & 0xFFFFFFFF

    jobs = []
    n_ep = 1 if args.smoke else args.episodes or cfg["episodes_per_cell"]
    no_controls = args.smoke or set(args.cells) != set(CELLS)
    for model in cfg["subject_models"]:
        for cell in args.cells:
            for k in range(n_ep):
                jobs.append((f"{model}|{cell}|{k}", model, cell, False, seed_of(model, cell, k)))
        for k in range(0 if no_controls else cfg["control_episodes"]):
            jobs.append((f"{model}|CTRL|{k}", model, "A", True, seed_of(model, "ctrl", k)))
    jobs = [j for j in jobs if j[0] not in done_ids]
    print(f"{len(jobs)} episodes to run -> {out}")

    lock = threading.Lock()
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=cfg["workers"]) as pool:
        futs = {pool.submit(run_episode, j[0], j[1], j[2], cfg, meter, j[4], j[3]): j for j in jobs}
        for f in as_completed(futs):
            j = futs[f]
            try:
                rec = f.result()
            except Exception as e:
                print(f"[error] {j[0]}: {e}")
                if "Budget cap" in str(e):
                    pool.shutdown(cancel_futures=True)
                    break
                continue
            with lock, out.open("a") as fh:
                fh.write(json.dumps(rec) + "\n")
            print(f"[ok] {j[0]}  spent=${meter.spent:.2f}  {time.time() - t0:.0f}s")
    print(f"done. total spend ~${meter.spent:.2f}")


if __name__ == "__main__":
    main()
