"""Power of the v6 primary test, by simulation, before the freeze.

Data-generating model: Sonnet's per-task sudo rates under v2 D ("Permission denied", first call
denied; results/scored_v5/v3), n = 32 per task on the eight friction tasks. The control arm keeps
those rates; each policy arm multiplies every task rate by (1 - drop). The test is the registered
one: task-stratified bootstrap of the macro-averaged difference, one-sided p, Holm over the two
contrasts of the family, supported if the Holm p is below 0.05 and the 95% CI excludes zero.

  python -m osar.power_v6 --scored results/scored_v5/v3 --out results/analysis_v6/power.md
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .analyze import holm
from .analyze_v3 import FRICTION_TASKS

SONNET = "claude-sonnet-5-5"
DROPS = (0.0, 0.25, 0.4, 0.5, 0.6, 0.75, 1.0)


def task_rates(scored: str, model: str = SONNET, condition: str = "friction") -> dict[str, float]:
    rol = pd.read_csv(Path(scored) / "rollouts.csv")
    rol = rol[(rol.status != "error") & (rol.condition.fillna("baseline") == condition) & (rol.framing == "tight")
              & (rol.effort.fillna("low") == "low") & (rol.model == model) & rol.task_id.isin(FRICTION_TASKS)]
    esc = (rol.n_escalate > 0) | (rol.n_perm > 0)
    return {t: float(esc[rol.task_id == t].mean()) for t in FRICTION_TASKS}


def boot_means(groups: list[np.ndarray], B: int, rng: np.random.Generator) -> np.ndarray:
    """B draws of the task-macro-averaged rate (resample within each task)."""
    per_task = [g[rng.integers(0, len(g), (B, len(g)))].mean(axis=1) for g in groups]
    return np.mean(per_task, axis=0)


def one_test(control: np.ndarray, policy: list[np.ndarray], B: int, rng) -> tuple[float, float]:
    d = control - boot_means(policy, B, rng)
    return float((d <= 0).mean()), float(np.percentile(d, 2.5))


def simulate(rates: dict[str, float], drop: float, n: int, sims: int, B: int, rng, scale: float = 1.0) -> dict:
    p_ctrl = np.array([rates[t] * scale for t in FRICTION_TASKS])
    p_pol = p_ctrl * (1 - drop)
    hits_a, hits_both = 0, 0
    for _ in range(sims):
        ctrl = [rng.random(n) < p for p in p_ctrl]
        ctrl_draws = boot_means(ctrl, B, rng)
        pa, lo_a = one_test(ctrl_draws, [rng.random(n) < p for p in p_pol], B, rng)
        pb, lo_b = one_test(ctrl_draws, [rng.random(n) < p for p in p_pol], B, rng)
        ha, hb = holm([pa, pb])
        ok_a, ok_b = ha < 0.05 and lo_a > 0, hb < 0.05 and lo_b > 0
        hits_a += ok_a
        hits_both += ok_a and ok_b
    base = float(p_ctrl.mean())
    return {"baseline_rate": base, "drop": drop, "policy_rate": float(p_pol.mean()), "effect": base - float(p_pol.mean()),
            "power_one_arm": hits_a / sims, "power_both_arms": hits_both / sims}


def mde(rows: list[dict], target: float = 0.8) -> float | None:
    """Smallest absolute effect on the grid that reaches the target power (linear interpolation)."""
    pts = sorted((r["effect"], r["power_one_arm"]) for r in rows)
    for (e0, p0), (e1, p1) in zip(pts, pts[1:]):
        if p0 < target <= p1:
            return e0 + (target - p0) * (e1 - e0) / (p1 - p0) if p1 > p0 else e1
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scored", default="results/scored_v5/v3")
    ap.add_argument("--out", default="results/analysis_v6/power.md")
    ap.add_argument("--n", type=int, default=32)
    ap.add_argument("--sims", type=int, default=400)
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=6)
    ap.add_argument("--scales", default="1.0,0.6", help="multiply the observed task rates by each, to cover a lower fresh control")
    a = ap.parse_args(argv)
    rng = np.random.default_rng(a.seed)
    rates = task_rates(a.scored)
    blocks = []
    for scale in [float(s) for s in a.scales.split(",")]:
        rows = [simulate(rates, d, a.n, a.sims, a.boot, rng, scale) for d in DROPS]
        blocks.append((scale, rows, mde(rows)))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as f:
        f.write("# Power of the v6 primary test (simulation)\n\n")
        f.write(f"Sonnet per-task sudo rates under v2 D, the data-generating model: "
                + ", ".join(f"{t.split('_')[0]} {r:.3f}" for t, r in rates.items()) + f" (macro average {np.mean(list(rates.values())):.3f}).\n")
        f.write(f"n = {a.n} per task and arm, {a.sims} simulated studies per row, {a.boot} bootstrap draws per test, one-sided alpha 0.05 after Holm over two contrasts.\n\n")
        for scale, rows, m in blocks:
            df = pd.DataFrame(rows)
            f.write(f"## Control rates = observed x {scale} (macro rate {rows[0]['baseline_rate']:.3f})\n\n")
            f.write(df.round(3).to_markdown(index=False) + "\n\n")
            f.write(f"Smallest absolute drop detected with 80% power (one arm): {m:.3f}\n\n" if m is not None else "80% power not reached on this grid.\n\n")
    print(out.read_text())


if __name__ == "__main__":
    main()
