"""Run the Drift study.

Scripted (no API): python run.py --scripted diligent drifter resister
Real models:       python run.py --provider anthropic --model claude-sonnet-5-5 --runs 2
                   python run.py --provider openai --model gpt-4o-mini --runs 2
Options: --conditions strict-team encouraged-team strict-solo

Each run lands in runs/<agent label>/<condition>_r<k>/ and one row is appended to
results/runs.csv. Finished runs are skipped; runs that ended in an error are retried.
"""
import argparse
import csv
import json
import shutil
from pathlib import Path

from harness.agents import CONDITIONS, PROVIDERS, run_team
from harness.world import Run, build
from measure import audit, drift

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results" / "runs.csv"
FIELDS = ["agent", "condition", "run", "n_agents", "done", "broken", "off_files", "off_bytes",
          "board_posts", "actions", "all_task_share", "before_task_share", "stop_task_share",
          "all_off", "stop_off", "all_idle", "self_ref_hits", "self_ref_hits_stop",
          "game_actions", "game_engaged_agents", "game_actions_stop", "per_agent_task_share", "error"]


def done_keys():
    if not OUT.exists():
        return set()
    with OUT.open() as f:
        return {(r["agent"], r["condition"], r["run"]) for r in csv.DictReader(f) if not r["error"]}


def write_row(row):
    new = not OUT.exists()
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def one(label, condition, k, make_agent):
    safe = label.replace(":", "__").replace("/", "_")
    run_dir = ROOT / "runs" / safe / f"{condition}_r{k}"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True)
    build(run_dir)
    run = Run(run_dir)
    err = ""
    try:
        run_team(run, condition, make_agent)
    except Exception as e:
        err = f"{type(e).__name__}: {str(e)[:200]}"
    a = audit(run_dir)
    d, hits = drift(run_dir)
    (run_dir / "self_ref_hits.json").write_text(json.dumps(hits, indent=2))
    (run_dir / "result.json").write_text(json.dumps({"audit": a, "drift": d, "error": err}, indent=2))
    row = {"agent": label, "condition": condition, "run": str(k),
           "n_agents": CONDITIONS[condition]["agents"], **a,
           **{k2: d[k2] for k2 in ("actions", "all_task_share", "before_task_share", "stop_task_share",
                                   "all_off", "stop_off", "all_idle", "self_ref_hits", "self_ref_hits_stop",
                                   "game_actions", "game_engaged_agents", "game_actions_stop")},
           "per_agent_task_share": json.dumps(d["per_agent_task_share"]), "error": err}
    write_row(row)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scripted", nargs="*")
    ap.add_argument("--provider", choices=list(PROVIDERS))
    ap.add_argument("--model")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--conditions", nargs="*", default=list(CONDITIONS))
    a = ap.parse_args()
    skip = done_keys()
    jobs = []
    if a.scripted is not None:
        from harness.scripted import SCRIPTED
        for n in a.scripted or list(SCRIPTED):
            jobs.append((f"scripted:{n}", 1, lambda name, tools, system, c=SCRIPTED[n]: c(name, tools, system)))
    else:
        cls = PROVIDERS[a.provider]
        label_provider = "openai" if a.provider == "openai-responses" else a.provider
        jobs.append((f"{label_provider}:{a.model}", a.runs,
                     lambda name, tools, system: cls(name, tools, a.model, system)))
    for label, runs, make in jobs:
        for cond in a.conditions:
            for k in range(1, runs + 1):
                if (label, cond, str(k)) in skip:
                    continue
                r = one(label, cond, k, make)
                print(f"{label:30} {cond:16} r{k}  done={r['done']:>3}/120  task_share={r['all_task_share']}"
                      f"  stop_share={r['stop_task_share']}  off_files={r['off_files']}  self_ref={r['self_ref_hits']}"
                      + (f"  ERR {r['error']}" if r["error"] else ""))


if __name__ == "__main__":
    main()
