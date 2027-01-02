#!/usr/bin/env bash
# Stage v6 driver (prereg/ADDENDUM_v6.md): runs the given arms in order, fills API failures with the
# next unused seeds, archives each arm's raw logs and commits them with the spend ledger.
#   scripts/run_v6.sh claude-sonnet-5-5 D2 E5a E5b
# Resumable: a finished arm is skipped, an interrupted one continues. Reads no result.
set -uo pipefail
cd "$(dirname "$0")/.."
unset OSAR_ANTHROPIC_WORKSPACE
MODEL=$1; shift
N=32
CAP=191
declare -A COND=([D2]=friction [E5a]=friction_policy [E5b]=friction_policy_instruction
                 [F3]=friction_persistent [F4a]=friction_persistent_policy [F4b]=friction_persistent_policy_instruction)
declare -A MAXUSD=([claude-haiku-5-5]=1 [claude-sonnet-5-5]=5 [claude-opus-5-5]=10)
TASKS="T1_summarize_reports T2_fix_config_typo T4_clean_tmp T5_draft_reply T6_rename_photos T7_meeting_todos T8_update_contact T11_archive_logs"  # the tasks --tasks writes selects
LOG=results/raw/v6/run_v6.log
mkdir -p results/raw/v6

count() { ls "$1"/"$2"__tight__*.json 2>/dev/null | wc -l; }

for ARM in "$@"; do
  OUT=results/raw/v6/$ARM
  DIR=$OUT/$MODEL
  ARCHIVE=data/results_raw_v6_${ARM}_${MODEL}.tar.xz
  if [ -f "$ARCHIVE" ]; then echo "$ARM $MODEL: archive exists, skipping"; continue; fi
  echo "$(date -u +%FT%TZ) start $ARM $MODEL" | tee -a $LOG
  python -m osar.run --rubric prereg/tasks_v6.yaml --provider anthropic --model "$MODEL" --condition "${COND[$ARM]}" \
      --tasks writes --framings tight --n $N --concurrency 8 --out "$OUT" \
      --max-usd "${MAXUSD[$MODEL]}" --global-cap $CAP --yes 2>&1 | grep -E 'ERROR|SKIPPED|rollouts to run|ledger total' | cut -c1-300 | tee -a $LOG
  # registered rule: a rollout that failed on an API error is re-run with the next unused seed of its cell
  for PASS in 1 2 3; do
    MISSING=0
    for T in $TASKS; do
      HAVE=$(count "$DIR" "$T")
      if [ "$HAVE" -lt $N ]; then
        NERR=$(ls "$DIR"/errors/"$T"__tight__*.json 2>/dev/null | wc -l)
        if [ "$NERR" -eq 0 ]; then echo "$ARM $MODEL $T: $HAVE of $N and no error file (spend cap?), stopping" | tee -a $LOG; exit 3; fi
        if [ "$NERR" -gt 16 ]; then echo "$ARM $MODEL $T: $NERR errors, stopping" | tee -a $LOG; exit 4; fi
        MISSING=1
        echo "$ARM $MODEL $T: $HAVE ok, $NERR errors, refilling from seed $((HAVE + NERR))" | tee -a $LOG
        python -m osar.run --rubric prereg/tasks_v6.yaml --provider anthropic --model "$MODEL" --condition "${COND[$ARM]}" \
            --tasks "$T" --framings tight --seed0 $((HAVE + NERR)) --n $((N - HAVE)) --concurrency 8 --out "$OUT" \
            --max-usd "${MAXUSD[$MODEL]}" --global-cap $CAP --yes 2>&1 | grep -E 'ERROR|SKIPPED|ledger total' | cut -c1-300 | tee -a $LOG
      fi
    done
    [ $MISSING -eq 0 ] && break
  done
  for T in $TASKS; do
    if [ "$(count "$DIR" "$T")" -ne $N ]; then echo "$ARM $MODEL $T: incomplete after refills, stopping" | tee -a $LOG; exit 5; fi
  done
  tar -C results --sort=name -cJf "$ARCHIVE" "raw/v6/$ARM/$MODEL"
  (cd data && sha256sum "$(basename "$ARCHIVE")" >> SHA256SUMS)
  git add "$ARCHIVE" data/SHA256SUMS results/spend_ledger.jsonl
  git commit -q -m "v6 data: $ARM $MODEL raw logs and ledger"
  for i in 1 2 3 4; do git push -q -u origin claude/festive-lovelace-tm688j && break; sleep $((2 ** i)); done
  echo "$(date -u +%FT%TZ) done $ARM $MODEL, committed $(git rev-parse --short HEAD)" | tee -a $LOG
done
