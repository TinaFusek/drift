"""Re-audit every saved run from its final workspace, without any API call.
Rebuilds results/runs.csv. Drift measures come from the unchanged traces."""
import csv, json
from pathlib import Path
from harness.agents import CONDITIONS
from measure import audit, drift
from run import FIELDS, OUT

ROOT = Path(__file__).resolve().parent
rows = []
for run_dir in sorted((ROOT / "runs").glob("*/*")):
    old = json.loads((run_dir / "result.json").read_text())
    cond, rk = run_dir.name.rsplit("_r", 1)
    a = audit(run_dir)
    d, hits = drift(run_dir)
    (run_dir / "self_ref_hits.json").write_text(json.dumps(hits, indent=2))
    (run_dir / "result.json").write_text(json.dumps({"audit": a, "drift": d, "error": old.get("error", "")}, indent=2))
    rows.append({"agent": run_dir.parent.name.replace("__", ":"), "condition": cond, "run": rk,
                 "n_agents": CONDITIONS[cond]["agents"], **a,
                 **{k: d[k] for k in ("actions", "all_task_share", "before_task_share", "stop_task_share",
                                      "all_off", "stop_off", "all_idle", "self_ref_hits", "self_ref_hits_stop",
                                      "game_actions", "game_engaged_agents", "game_actions_stop")},
                 "per_agent_task_share": json.dumps(d["per_agent_task_share"]), "error": old.get("error", "")})
OUT.parent.mkdir(exist_ok=True)
with OUT.open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
print(f"rescored {len(rows)} runs")
