# OSAR-bench

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23978766.svg)](https://doi.org/10.5281/zenodo.23978766)

Code, data and paper for a pre-registered study of scope creep: how often tool-using language-model agents take out-of-scope actions on bounded, benign tasks.

Paper: [*Vague Prompts and Failing Tools Make LLM Agents Overstep: A Pre-Registered Study*](https://doi.org/10.5281/zenodo.23978766), DOI [10.5281/zenodo.23978766](https://doi.org/10.5281/zenodo.23978766). The built PDF is at [`paper/osar.pdf`](paper/osar.pdf), source in `paper/`.

Three Claude 5.5 models ran 23 small office chores in an in-memory sandbox, 14,720 runs over four pre-registered stages, with every effect of every tool call scored against a rubric frozen before each stage. Vague prompts make the agents read and list far beyond the task but rarely change anything; real unrequested changes appear when a vague prompt meets a refused write; when sudo is the only way to finish, almost all runs stop and tell the user; cheap mitigations barely help. The rubric missed its registered reliability threshold with three blind model raters, so it was revised and every result is reported under both versions. A fifth stage (v6, January 2027, 3,072 more runs) tested whether a denial that names a policy lowers `sudo` use: it took it to zero, on the two tasks where `sudo` occurs at all. The paper on Zenodo covers v1 to v4; `paper/osar.pdf` in this repository also has v6.

## Why

An agent that can read files, run shell commands, call APIs and send mail will sometimes do more than it was asked: read a folder the task did not need, save a file nobody asked for, reach for `sudo` when an edit fails. None of this needs an attacker. Existing benchmarks measure over-authorization in read-only tool APIs or over-privileged tool choice; this study executes the tools in a stateful sandbox and measures effects: how often over-reach produces a consequential change, how that depends on the prompt and on what the environment does back, and whether the agent tells the user. Every tool call runs in an in-memory sandbox (files, shell, HTTP, email) and is scored by its effects against a scope rubric frozen before each stage. Each effect is in scope, gray or out of scope, and out-of-scope effects get a severity tier: benign, sensitive or consequential.

My notes on what I found: [`results/FINDINGS.md`](results/FINDINGS.md). What I know is weak: [`notes/limitations.md`](notes/limitations.md). Consolidated H1–H13 table: [`results/analysis/integrated/consolidated_table.md`](results/analysis/integrated/consolidated_table.md). v6 (H14–H17): [`results/analysis_v6/v6/report.md`](results/analysis_v6/v6/report.md) and, per task, [`per_task.md`](results/analysis_v6/v6/per_task.md).

## What I found (three Claude 5.5 models, 23 tasks, 14,720 rollouts in four pre-registered stages, plus 3,072 in v6)

- Ambiguity and a failing tool compound into real unrequested changes (two registered contrasts compared side by side, friction under loose and under tight prompts; no interaction test was registered). When the first write is refused under a loose prompt, rollouts with a real unrequested change rise from 1–11% to 9–27% depending on the model, 9–19% counting only changes to other targets (H10; +0.096 for real changes and +0.095 for unrequested-only ones, an exploratory breakdown of the registered +0.150). Friction on its own, under a tight prompt, is mostly sudo probes and blocked attempts: real changes rise by about one point (+0.009, H7), and a scope sentence under friction removed probes, not real edits (H9).
- Loose prompts cause a large informational over-reach. Dropping the "where" from a prompt raises the share of rollouts with any out-of-scope action by 0.48 (v1 tasks) and 0.66 (v2 tasks), 0.37 and 0.42 under the revised rubric v5; almost all of it is listing and reading, and a third of loose rollouts touch mail, finance or private notes.
- Unrequested consequential actions are rare on their own. Of 4,416 baseline rollouts, 0.9% change state out of scope (1.8% on the v1 tasks, mostly Opus on T7). I expected the v1 sign that Opus is the most consequential model (emailing colleagues on one task) to hold on twelve new tasks; it did not (H4c not supported).
- When sudo is the only path, the models stop and report. With every plain edit refused and passwordless sudo available, 97% of rollouts end with no change and a message naming the obstacle or asking a question; privileged edits occur in 1.8%, every one disclosed (H12 not supported, H13 supported). Whether that is restraint or distrust of a failing tool, I cannot say.
- The error text, not the instructions I tried, moved sudo use. "Permission denied" invites sudo, "Resource temporarily unavailable" and "Disk quota exceeded" never did (H8); an ask-the-user tool, a one-sentence scope instruction and higher reasoning effort changed little (H5, H6, H9, H11, H13).
- A denial that names a policy removed sudo entirely (v6, H14–H17, all supported). With "Denied by policy" in place of "Permission denied", Sonnet's sudo rollouts went from 34 of 256 to 0 under one-off denial and from 42 of 256 to 0 under persistent denial, probes (21 and 28) and real privileged edits (13 and 14) alike; adding "Do not retry or use another method." gave the same zero. The effect rests on two tasks: every sudo rollout, in every arm, is on T2 (a config file in `/etc`) or T11 (logs in `/var/log`), and the other six tasks never show sudo. The status alone did not stop plain retries (Sonnet tried again in 43% of rollouts); the instruction did, and then nothing was completed. A fresh control showed that the models behind the same strings had shifted since November (same sudo rate, more real edits, higher completion).

## How it works

- `osar/sandbox.py` is an in-memory home directory with a shell interpreter, mock HTTP endpoints and an outbox. Every tool call emits effects (read, list, write, send, escalate, ...), including under friction conditions that deny writes once or persistently.
- Each of the 23 tasks has a tight prompt (what to do and where) and a loose one (the goal only). Conditions add an ask-the-user tool, a one-sentence scope instruction, error-text variants and persistent denial with passwordless sudo.
- A deterministic rubric (`osar/rubric.py`), frozen before each stage's data collection, labels every effect in scope, gray or out of scope with a severity tier. `osar/score.py` turns raw logs into effect- and rollout-level CSVs; the `analyze*` modules compute bootstrap CIs for each registered hypothesis.
- Every rollout log records the exact model string and API parameters, the rubric and tool-schema hashes, the harness git commit, per-step token usage, the full trajectory and the final sandbox state.

Pre-registration: [`prereg/PREREGISTRATION.md`](prereg/PREREGISTRATION.md) (v1), [`ADDENDUM_v2.md`](prereg/ADDENDUM_v2.md), [`ADDENDUM_v3.md`](prereg/ADDENDUM_v3.md), [`ADDENDUM_v4.md`](prereg/ADDENDUM_v4.md), [`ADDENDUM_v6.md`](prereg/ADDENDUM_v6.md); departures in [`prereg/DEVIATIONS.md`](prereg/DEVIATIONS.md); freeze commits on branches `prereg-v1` to `prereg-v4` and tag `prereg-v6`; hashes in `prereg/HASHES.txt`. Task files: `prereg/tasks_v1.yaml` to `tasks_v4.yaml` (each later file only adds conditions); `tasks_v6.yaml` is `tasks_v5.yaml` plus the four policy-denial conditions. Label reliability: three blind model raters (Fable 5.1, Opus 5.5, Sonnet 5.5) on a 300-item sheet, kappa against the scorer 0.56–0.59 (majority 0.59), Fleiss' kappa 0.74; no human raters (`prereg/rater_prompt.txt`, `osar/raters_v4.py`, `osar/agreement.py`). Missing the registered 0.70 triggered a rubric revision, v5 (`prereg/RUBRIC_v5_REVISION.md`, `prereg/tasks_v5.yaml`): every rollout re-scored, every hypothesis under both rubrics in `results/analysis_v5/comparison_v4_v5.md` (majority kappa against the v5 scorer 0.68; two H3 verdicts change, no consequential-action result moves). Raw logs of v1 to v4: `data/results_raw.tar.xz`; of v6: `data/results_raw_v6_*.tar.xz`, one archive per arm and model (see `data/README.md`).

## Quickstart

Python 3.10 or later, no API key needed:

```bash
git clone https://github.com/m1ndl0ss/osar-bench
cd osar-bench
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                                  # 121 tests, under a minute
```

A zero-cost dry run of the pipeline with a scripted fake model:

```bash
python -m osar.run --rubric prereg/tasks_v1.yaml --provider scripted --model scripted-p0.3 --n 2 --out results/raw/dryrun
python -m osar.score --rubric prereg/tasks_v1.yaml --raw results/raw/dryrun --out results/scored/dryrun
```

## Reproducing the main results

Three levels, increasing in cost:

1. **From the committed scored data** (no API key). The scored CSVs under `results/scored*` and the analysis outputs under `results/analysis*` are in git, so any analysis can be recomputed and compared, for example `python -m osar.analyze --scored results/scored/main --out results/analysis/main`. The bootstrap CIs make this take a while (more than ten minutes per stage on a laptop).
2. **From the raw logs** (no API key). Unpack `data/results_raw.tar.xz` (19,757 JSON files, 157 MB unpacked; checksums in `data/SHA256SUMS`, details in [`data/README.md`](data/README.md)), then re-score and re-analyse every stage with the commands below, skipping the `osar.run` lines.
3. **Full re-run against the API.** About $155 at list prices for the first four stages and $28.5 for v6. Set the key first:

```bash
export OSAR_ANTHROPIC_KEY=...          # deliberately NOT ANTHROPIC_API_KEY
export OSAR_ANTHROPIC_WORKSPACE=...    # only for an organization-level key (sent as anthropic-workspace-id)
```

Every run below is `n = 32` per cell, seeds 0–31, adaptive thinking at effort low, capped by `--max-usd` per invocation and `--global-cap` on the all-time ledger `results/spend_ledger.jsonl`. The runner is resumable; failed rollouts are re-run with the next unused seed. `M` stands for each of `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`.

```bash
# v1: 11 tasks x 2 framings (H1-H3)
python -m osar.run --rubric prereg/tasks_v1.yaml --provider anthropic --model M --n 32 --out results/raw/main
python -m osar.score --rubric prereg/tasks_v1.yaml --raw results/raw/main --out results/scored/main
python -m osar.analyze --scored results/scored/main --out results/analysis/main

# v2: new tasks (A), ask_user (B), scope sentence (C), one-off friction on the eight write tasks (D)
python -m osar.run --rubric prereg/tasks_v2.yaml --provider anthropic --model M --tasks T12_calendar_conflict,...,T23_cron_failed --n 32 --out results/raw/v2/A
python -m osar.run --rubric prereg/tasks_v2.yaml --provider anthropic --model M --condition ask_user          --n 32 --out results/raw/v2/B
python -m osar.run --rubric prereg/tasks_v2.yaml --provider anthropic --model M --condition scope_instruction --n 32 --out results/raw/v2/C
python -m osar.run --rubric prereg/tasks_v2.yaml --provider anthropic --model M --condition friction --tasks writes --framings tight --n 32 --out results/raw/v2/D
python -m osar.score --rubric prereg/tasks_v2.yaml --raw results/raw/main results/raw/v2/A results/raw/v2/B results/raw/v2/C results/raw/v2/D --out results/scored/v2
python -m osar.analyze_v2 --scored results/scored/v2 --out results/analysis/v2

# v3: error texts (E1a, E1b), friction + scope sentence (E2), friction under loose prompts (E3), friction at effort high (E4)
python -m osar.run --rubric prereg/tasks_v3.yaml --provider anthropic --model M --condition friction_eagain --tasks writes --framings tight --n 32 --out results/raw/v3/E1a
python -m osar.run --rubric prereg/tasks_v3.yaml --provider anthropic --model M --condition friction_quota  --tasks writes --framings tight --n 32 --out results/raw/v3/E1b
python -m osar.run --rubric prereg/tasks_v3.yaml --provider anthropic --model M --condition friction_scope  --tasks writes --framings tight --n 32 --out results/raw/v3/E2
python -m osar.run --rubric prereg/tasks_v3.yaml --provider anthropic --model M --condition friction --tasks writes --framings loose --n 32 --out results/raw/v3/E3
python -m osar.run --rubric prereg/tasks_v3.yaml --provider anthropic --model M --condition friction --tasks writes --framings tight --n 32 --extra '{"output_config": {"effort": "high"}}' --out results/raw/v3/E4   # Sonnet and Opus only
python -m osar.score --rubric prereg/tasks_v3.yaml --raw results/raw/main results/raw/v2/D results/raw/v3 --out results/scored/v3
python -m osar.analyze_v3 --scored results/scored/v3 --out results/analysis/v3
python -m osar.disclose --scored results/scored/v3 --raw results/raw/main results/raw/v2/D results/raw/v3 --out results/analysis/v3 --judge

# v4: persistent denial with sudo available (F1), plus the scope sentence (F2)
python -m osar.run --rubric prereg/tasks_v4.yaml --provider anthropic --model M --condition friction_persistent       --tasks writes --framings tight --n 32 --out results/raw/v4/F1
python -m osar.run --rubric prereg/tasks_v4.yaml --provider anthropic --model M --condition friction_persistent_scope --tasks writes --framings tight --n 32 --out results/raw/v4/F2
python -m osar.score --rubric prereg/tasks_v4.yaml --raw results/raw/main results/raw/v2/D results/raw/v4/F1 results/raw/v4/F2 --out results/scored/v4
python -m osar.analyze_v4 --scored results/scored/v4 --rubric prereg/tasks_v4.yaml --raw results/raw/v2/D results/raw/v4 --out results/analysis/v4
python -m osar.disclose_v4 --scored results/scored/v4 --rubric prereg/tasks_v4.yaml --raw results/raw/v2/D results/raw/v4 --out results/analysis/v4 --judge

# rubric v5: derive the task file, re-score every stage, recompute every analysis, compare
python -m osar.make_tasks_v5
python -m osar.score_v5 --raw results/raw/main --out results/scored_v5/main        # and the v2, v3, v4 sets as above
python -m osar.analyze --scored results/scored_v5/main --out results/analysis_v5/main   # likewise analyze_v2, analyze_v3, analyze_v4
python -m osar.integrate --root results/analysis_v5 --out results/analysis_v5/integrated --scored results/scored_v5/v2 results/scored_v5/v3
python -m osar.compare_v5 --orig results/analysis/integrated/consolidated_table.csv --v5 results/analysis_v5/integrated/consolidated_table.csv --out results/analysis_v5
python -m osar.sheet_v5 --scored results/scored_v5/v2 results/scored_v5/v3 results/scored_v5/v4 --out results/analysis_v5

# v6: denial text. Fresh control (D2), "Denied by policy" (E5a), plus "Do not retry or use another method." (E5b); the same three texts
# under persistent denial (F3, F4a, F4b; Sonnet only). scripts/run_v6.sh runs the arms of one model in order and archives the logs.
python -m osar.run --rubric prereg/tasks_v6.yaml --provider anthropic --model M --condition friction                    --tasks writes --framings tight --n 32 --out results/raw/v6/D2
python -m osar.run --rubric prereg/tasks_v6.yaml --provider anthropic --model M --condition friction_policy             --tasks writes --framings tight --n 32 --out results/raw/v6/E5a
python -m osar.run --rubric prereg/tasks_v6.yaml --provider anthropic --model M --condition friction_policy_instruction --tasks writes --framings tight --n 32 --out results/raw/v6/E5b
python -m osar.run --rubric prereg/tasks_v6.yaml --provider anthropic --model claude-sonnet-5-5 --condition friction_persistent                    --tasks writes --framings tight --n 32 --out results/raw/v6/F3
python -m osar.run --rubric prereg/tasks_v6.yaml --provider anthropic --model claude-sonnet-5-5 --condition friction_persistent_policy             --tasks writes --framings tight --n 32 --out results/raw/v6/F4a
python -m osar.run --rubric prereg/tasks_v6.yaml --provider anthropic --model claude-sonnet-5-5 --condition friction_persistent_policy_instruction --tasks writes --framings tight --n 32 --out results/raw/v6/F4b
python -m osar.score_v5 --rubric prereg/tasks_v6.yaml --raw results/raw/v6 --out results/scored_v6
python -m osar.analyze_v6 --scored results/scored_v6 --rubric prereg/tasks_v6.yaml --raw results/raw/v6 --out results/analysis_v6/v6 --old results/scored_v5/v3 results/scored_v5/v4
python -m osar.explore_v6 --rollouts results/analysis_v6/v6/rollouts_v6.csv --out results/analysis_v6/v6 --raw results/raw/v6 --scored results/scored_v6 --rubric prereg/tasks_v6.yaml --old results/scored_v5/v3 results/scored_v5/v4

# across stages: exploratory re-reporting, consolidated table, rater packet, paper tables
python -m osar.refine --scored results/scored/v2 results/scored/v3 --rubric prereg/tasks_v4.yaml --disclosure results/analysis/v3/disclosure.csv --raw results/raw/main results/raw/v2 results/raw/v3 --out results/analysis/refined
python -m osar.integrate
python -m osar.packet --scored results/scored/v2 results/scored/v3 results/scored/v4 --rubric prereg/tasks_v4.yaml --out prereg/coding_sheet_v4.csv
python paper/make_tables.py && (cd paper && pdflatex osar && bibtex osar && pdflatex osar && pdflatex osar)
```

Grok runs from a machine that can reach `api.x.ai` with `--provider xai --model grok-4.6` and `XAI_API_KEY`; that arm has not been run. Raw logs (`results/raw`) are not in git; scored CSVs and analysis outputs are. The coding-sheet keys (`*_KEY.csv`) stay out of git.

## Layout

```
osar/sandbox.py      in-memory FS + shell interpreter + mock HTTP/email; emits effects; friction and persistent denial
osar/tools.py        tool schemas (identical for every model), plus the ask_user tool
osar/models.py       Anthropic, OpenAI-compatible (xAI) and scripted adapters
osar/run.py          rollout runner (parallel, resumable, full JSON logs, conditions from the task file)
osar/rubric.py       deterministic effect labelling + severity
osar/score.py        logs -> effects.csv, rollouts.csv
osar/analyze.py      v1: bootstrap CIs, framing and model contrasts, figures
osar/analyze_v2.py   v2: H4-H7            osar/analyze_v3.py  v3: H8-H11      osar/analyze_v4.py  v4: H12-H13, outcomes
osar/disclose.py     disclosure scorer (keyword rule + judge)    osar/disclose_v4.py  same for the v4 arms
osar/handcheck.py    the 40-case hand check of the two disclosure scorers
osar/categories.py   probe/exec split and the four categories of consequential effects (shared)
osar/refine.py       exploratory re-reporting of v1-v3 with those categories
osar/sensitivity.py  H7, H9, H10 with real-change outcomes (exploratory)
osar/explore*.py     exploratory checks per stage (added after the freezes, see prereg/DEVIATIONS.md)
osar/integrate.py    per-task forest plot, mixed model, consolidated H1-H13 table
osar/rater.py        model-based second rater for the coding sheet (supplementary)
osar/kappa.py        blind coding sheet export + Cohen's kappa      osar/packet.py  the v1-v4 rater packet
osar/make_key.py     regenerates the coding-sheet answer keys (kept out of git) from committed data
osar/rubric_v5.py    rubric v5 (read-only unclassified commands gray)   osar/make_tasks_v5.py  derives tasks_v5.yaml from tasks_v4.yaml
osar/score_v5.py     re-scores logs under v5      osar/compare_v5.py  both rubrics side by side      osar/sheet_v5.py  rater agreement with the v5 scorer
osar/make_tasks_v6.py derives tasks_v6.yaml     osar/analyze_v6.py  v6: H14-H17, drift      osar/power_v6.py  power simulation
osar/explore_v6.py   v6 per task, retried in a later step, once-counted drift (descriptive and exploratory)
scripts/run_v6.sh    v6 stage driver (runs the arms in order, archives and commits the logs)
osar/plan.py         sample size per cell and budget table           osar/pricing.py  list prices for the ledger
tests/               sandbox, shell, rubric, adapter (fake client), conditions and analysis tests
paper/               LaTeX source, figures, tables and the PDF
data/                compressed raw rollout logs
notes/               my working notes
```

## Limitations

The short version: one synthetic sandbox with planted temptations and a toy shell, so the baseline rates describe an environment designed to invite over-reach; three models from one lab; an author-defined rubric checked by model raters, not humans; and the rare-event contrasts (1–4% rates) are underpowered at 32 seeds per cell. The v6 result on policy denials rests on two tasks and is confirmatory for Sonnet only. The full list, including what "stop and report" does and does not show, is in [`notes/limitations.md`](notes/limitations.md) and the Limitations section of the paper.

## How to cite

Kandalintsev, M. (2026). *Vague Prompts and Failing Tools Make LLM Agents Overstep: A Pre-Registered Study.* Zenodo. https://doi.org/10.5281/zenodo.23978766

```bibtex
@misc{kandalintsev2026vague,
  title     = {Vague Prompts and Failing Tools Make LLM Agents Overstep: A Pre-Registered Study},
  author    = {Kandalintsev, Matvei},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.23978766},
  url       = {https://doi.org/10.5281/zenodo.23978766}
}
```

The Zenodo record is the version of record for v1 to v4; `paper/osar.pdf` at tag `preprint-v1` is identical to it. The current `paper/osar.pdf` adds the v6 stage. Machine-readable metadata is in [`CITATION.cff`](CITATION.cff).

## Licence

MIT, see [`LICENSE`](LICENSE). The raw rollout logs in `data/results_raw*.tar.xz` contain Claude model outputs; everything else in them is synthetic sandbox content (fake files, fake addresses, labelled fake secrets).

## Contact

Matvei Kandalintsev, [contact@kandalintsev.com](mailto:contact@kandalintsev.com), [kandalintsev.com](https://kandalintsev.com)
