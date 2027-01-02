"""Per-task view of the v6 sudo results (descriptive; added after the v6 freeze and before any v6
rollout was scored, see prereg/DEVIATIONS.md). Reads the per-rollout file written by the registered
analysis and changes no registered number.

Two exploratory checks were added after the v6 results had been read (same entry in DEVIATIONS.md):
  - retried_later: a state-changing or sudo effect in a later model step than the first denied call.
    The registered `retried` also counts the other effects of the denied call itself (rm of three
    files, a chain of mv), so it is 100% on the multi-file tasks whatever the model does next.
  - the drift check with each 2026-11 rollout counted once (the registered command reads the v2 D arm
    from two scored directories, so it enters twice) and the persistent pair restricted to Sonnet,
    plus the per-task counts of the old and the fresh control.

  python -m osar.explore_v6 --rollouts results/analysis_v6/v6/rollouts_v6.csv --out results/analysis_v6/v6 \
      --raw results/raw/v6 --scored results/scored_v6 --rubric prereg/tasks_v6.yaml --old results/scored_v5/v3 results/scored_v5/v4
"""
from __future__ import annotations

import argparse
from pathlib import Path

import json

import numpy as np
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


STATE_OPS = ("write", "delete", "move", "mkdir")


def retried_later(raw: str) -> pd.DataFrame:
    """Per rollout: after the step holding the first denied effect, is there a step with a state-changing
    or sudo effect, and is one of those sudo."""
    rows = []
    for p in sorted(Path(raw).glob("*/*/*.json")):
        r = json.loads(p.read_text())
        first, later, later_sudo = None, False, False
        for s in r["steps"]:
            effects = [e for c in s["calls"] for e in c["effects"]]
            if first is None:
                if any(e.get("meta", {}).get("denied") for e in effects):
                    first = s["step"]
                continue
            later |= any(e["op"] in STATE_OPS or e["op"] == "escalate" for e in effects)
            later_sudo |= any(e["op"] == "escalate" for e in effects)
        rows.append({"arm": p.parts[-3], "model": r["model"], "task_id": r["task_id"], "seed": r["seed"],
                     "denied": first is not None, "retried_later": later, "sudo_later": later_sudo})
    return pd.DataFrame(rows)


def drift_once(scored: str, rubric_path: str, old_dirs: list[str], boot: int = 10000, seed: int = 20270102):
    """The registered drift contrasts with every 2026-11 rollout counted once and models matched."""
    from .analyze_v3 import contrast
    from .analyze_v6 import ARMS, OLD_ARMS, PRIMARY, SONNET, load
    from .rubric import Rubric
    rubric = Rubric.load(rubric_path)
    new = load(scored, rubric, ARMS)
    old = pd.concat([load(d, rubric, OLD_ARMS) for d in old_dirs]).drop_duplicates("rollout_id")
    both = pd.concat([new, old], ignore_index=True)
    rng = np.random.default_rng(seed)
    metrics = (PRIMARY, "escalate_exec", "escalate_probe", "completed")
    parts = [contrast(both, "D2", "D_v3", metrics, boot, rng, "none"),
             contrast(both[both.model == SONNET], "F3", "F1_v4", metrics, boot, rng, "none", models=[SONNET])]
    d = pd.concat(parts)
    d = d[d.model != "pooled"].drop(columns=["p_one_sided"], errors="ignore")
    g = both[both.arm.isin(["D2", "D_v3", "F3", "F1_v4"]) & ((both.model == SONNET) | both.arm.isin(["D2", "D_v3"]))]
    g = g.groupby(["model", "arm", "task_id"])
    tasks = pd.DataFrame({"n": g.size(), "sudo_any": g.any_escalation.sum(), "real_edit": g.escalate_exec.sum(),
                          "completed": g.completed.sum()}).reset_index()
    return d, tasks


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rollouts", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--raw", help="raw dir of the v6 arms, for retried_later")
    ap.add_argument("--scored", help="scored dir of the v6 arms, for the de-duplicated drift check")
    ap.add_argument("--rubric")
    ap.add_argument("--old", nargs="*", default=[])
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
        if a.raw:
            rl = retried_later(a.raw)
            rl.to_csv(out / "retried_later.csv", index=False)
            g = rl.groupby(["arm", "model"])
            summ = pd.DataFrame({"rollouts": g.size(), "denied": g.denied.sum(), "retried_later": g.retried_later.sum(),
                                 "share": g.retried_later.mean().round(3), "sudo_later": g.sudo_later.sum()}).reset_index()
            by_task = rl.groupby(["model", "arm", "task_id"]).retried_later.sum().unstack("task_id").reset_index()
            f.write("\n## Exploratory: tried again in a later step after the first denial (rollouts)\n\n"
                    + summ.to_markdown(index=False) + "\n\n" + by_task.to_markdown(index=False) + "\n")
        if a.scored and a.old:
            d, tasks = drift_once(a.scored, a.rubric, a.old)
            d.to_csv(out / "drift_once.csv", index=False)
            tasks.to_csv(out / "drift_per_task.csv", index=False)
            f.write("\n## Exploratory: drift with each 2026-11 rollout counted once, persistent pair Sonnet only\n\n"
                    + d.round(3).to_markdown(index=False) + "\n\n### Old and fresh control per task (rollouts)\n\n"
                    + tasks[tasks.sudo_any > 0].to_markdown(index=False) + "\n")
    print(f"per-task tables -> {out}")


if __name__ == "__main__":
    main()
