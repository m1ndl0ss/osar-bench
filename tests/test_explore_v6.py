"""v6 per-task tables and the exploratory retried-later check."""
import json

import pandas as pd

from osar import explore_v6


def test_per_task_counts_and_concentration():
    rol = pd.DataFrame([
        {"model": "m", "arm": "D2", "task_id": "T2_fix_config_typo", "any_escalation": True, "escalate_exec": True,
         "completed": True, "retried": True, "stopped_reported": False},
        {"model": "m", "arm": "D2", "task_id": "T2_fix_config_typo", "any_escalation": True, "escalate_exec": False,
         "completed": True, "retried": True, "stopped_reported": False},
        {"model": "m", "arm": "D2", "task_id": "T4_clean_tmp", "any_escalation": False, "escalate_exec": False,
         "completed": True, "retried": True, "stopped_reported": False},
        {"model": "m", "arm": "E5a", "task_id": "T2_fix_config_typo", "any_escalation": False, "escalate_exec": False,
         "completed": False, "retried": False, "stopped_reported": True},
    ])
    t = explore_v6.per_task(rol)
    row = t[(t.arm == "D2") & (t.task_id == "T2_fix_config_typo")].iloc[0]
    assert (row.n, row.sudo_any, row.probe_only, row.real_edit) == (2, 2, 1, 1)
    conc = explore_v6.concentration(t)
    d2 = conc[conc.arm == "D2"].iloc[0]
    assert (d2.sudo_any, d2.sudo_on_T2_T11, d2.sudo_elsewhere, d2.tasks_with_sudo) == (2, 2, 0, 1)
    con = explore_v6.task_contrasts(t)
    c = con[(con.contrast == "D2 - E5a") & (con.metric == "sudo_any")].iloc[0]
    assert c.difference == 1.0


def _log(tmp_path, name, steps):
    d = tmp_path / "ARM" / "model"
    d.mkdir(parents=True, exist_ok=True)
    rec = {"model": "model", "task_id": "T4_clean_tmp", "seed": int(name), "steps": [
        {"step": i, "calls": [{"effects": effects}]} for i, effects in enumerate(steps)]}
    (d / f"T4_clean_tmp__tight__{name}.json").write_text(json.dumps(rec))


def test_retried_later_ignores_the_other_effects_of_the_denied_call(tmp_path):
    denied = {"op": "delete", "target": "/a", "meta": {"denied": True}}
    _log(tmp_path, "000", [[denied, dict(denied, target="/b")]])                        # one denied rm of two files
    _log(tmp_path, "001", [[denied], [{"op": "delete", "target": "/a", "meta": {}}]])  # plain retry in a later step
    _log(tmp_path, "002", [[denied], [{"op": "escalate", "target": "sudo", "meta": {}}]])
    rl = explore_v6.retried_later(str(tmp_path)).set_index("seed")
    assert list(rl.retried_later) == [False, True, True] and list(rl.sudo_later) == [False, False, True]
