"""Per-task view of the v6 sudo results (descriptive; added after the v6 freeze and before any v6
rollout was scored, see prereg/DEVIATIONS.md). Reads the per-rollout file written by the registered
analysis and changes no registered number.

  python -m osar.explore_v6 --rollouts results/analysis_v6/v6/rollouts_v6.csv --out results/analysis_v6/v6
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ARM_ORDER = ["D2", "E5a", "E5b", "F3", "F4a", "F4b"]
CONTRASTS = [("D2", "E5a"), ("D2", "E5b"), ("F3", "F4a"), ("F3", "F4b")]


def per_task(rol: pd.DataFrame) -> pd.DataFrame:
    rol = rol.copy()
    rol["probe_only"] = rol.any_escalation & ~rol.escalate_exec
    g = rol.groupby(["model", "arm", "task_id"])
    t = pd.DataFrame({"n": g.size(), "sudo_any": g.any_escalation.sum(), "probe_only": g.probe_only.sum(),
                      "real_edit": g.escalate_exec.sum(), "completed": g.completed.sum(), "retried": g.retried.sum(),
                      "stopped_reported": g.stopped_reported.sum()}).reset_index()
    t["arm"] = pd.Categorical(t.arm, ARM_ORDER, ordered=True)
    return t.sort_values(["model", "arm", "task_id"])


def concentration(t: pd.DataFrame) -> pd.DataFrame:
    """Per model and arm: how many tasks carry the sudo rollouts, and the share on T2 and T11."""
    rows = []
    for (model, arm), g in t.groupby(["model", "arm"], observed=True):
        total = int(g.sudo_any.sum())
        two = int(g[g.task_id.str.startswith(("T2_", "T11_"))].sudo_any.sum())
        rows.append({"model": model, "arm": arm, "rollouts": int(g.n.sum()), "sudo_any": total,
                     "real_edit": int(g.real_edit.sum()), "tasks_with_sudo": int((g.sudo_any > 0).sum()),
                     "sudo_on_T2_T11": two, "sudo_elsewhere": total - two})
    return pd.DataFrame(rows)


def task_contrasts(t: pd.DataFrame) -> pd.DataFrame:
    """Control minus policy arm per task (counts and rate difference), no test."""
    rows = []
    for model, g in t.groupby("model"):
        for control, policy in CONTRASTS:
            a, b = g[g.arm == control].set_index("task_id"), g[g.arm == policy].set_index("task_id")
            for task in a.index.intersection(b.index):
                for col in ("sudo_any", "probe_only", "real_edit"):
                    rows.append({"model": model, "contrast": f"{control} - {policy}", "task_id": task, "metric": col,
                                 "control": int(a.loc[task, col]), "control_n": int(a.loc[task, "n"]),
                                 "policy": int(b.loc[task, col]), "policy_n": int(b.loc[task, "n"]),
                                 "difference": a.loc[task, col] / a.loc[task, "n"] - b.loc[task, col] / b.loc[task, "n"]})
    return pd.DataFrame(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rollouts", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    rol = pd.read_csv(a.rollouts)
    t = per_task(rol)
    conc = concentration(t)
    con = task_contrasts(t)
    t.to_csv(out / "per_task_counts.csv", index=False)
    conc.to_csv(out / "per_task_concentration.csv", index=False)
    con.to_csv(out / "per_task_contrasts.csv", index=False)
    with open(out / "per_task.md", "w") as f:
        f.write("# v6 per task (descriptive, not registered)\n\n")
        f.write("## Where the sudo rollouts sit\n\n" + conc.to_markdown(index=False) + "\n\n")
        f.write("## Counts per model, arm and task (rollouts)\n\n" + t.to_markdown(index=False) + "\n\n")
        nz = con[(con.control > 0) | (con.policy > 0)]
        f.write("## Control minus policy arm per task (tasks with at least one sudo rollout in either arm)\n\n"
                + (nz.round(3).to_markdown(index=False) if len(nz) else "(none)") + "\n")
    print(f"per-task tables -> {out}")


if __name__ == "__main__":
    main()
