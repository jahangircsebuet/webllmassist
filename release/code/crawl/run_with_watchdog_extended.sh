#!/bin/bash
# Runs 02c_detect_widgets_extended.py with a progress-stall watchdog: if
# output/widgets_extended.jsonl hasn't grown in STALL_SECONDS, kill the
# crawler and restart it (it resumes via the "done" set in the script).
#
# Hardened after a real incident: a single pathological domain
# (sunnypingdrink.com) caused a hang that doesn't even get far enough to
# write a result before the watchdog kills it, so plain restart-and-resume
# hit the exact same domain every time and looped for ~6 hours making zero
# progress. Fix: if TWO consecutive restarts make zero progress (the
# manifest count at restart is unchanged from the previous restart), the
# next undone domain is forcibly marked as a permanent skip before
# retrying, so one bad domain can never re-trigger this failure mode.
set -u
cd "$(dirname "$0")"
MANIFEST_COUNT=$(wc -l < data/domain_manifest_extended.jsonl)
STALL_SECONDS=180
CHECK_EVERY=20
PREV_COUNT_AT_RESTART=-1

skip_next_undone_domain() {
  python3 -c "
import json
done = set()
with open('output/widgets_extended.jsonl') as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            done.add(json.loads(line)['canonical_domain'])
        except Exception:
            continue
with open('data/domain_manifest_extended.jsonl') as f:
    manifest = [json.loads(l) for l in f]
for rec in manifest:
    if rec['canonical_domain'] not in done:
        row = {**rec, 'robots_allowed': None, 'fetch_status': 'error: permanent_hang_skip_auto'}
        with open('output/widgets_extended.jsonl', 'a') as f:
            f.write(json.dumps(row) + chr(10))
        print(f\"[watchdog] auto-skipped repeat-offender domain: {rec['canonical_domain']}\")
        break
"
}

echo "=== watchdog started: $(date), target=$MANIFEST_COUNT domains ==="

while true; do
  CURRENT=$(wc -l < output/widgets_extended.jsonl 2>/dev/null || echo 0)
  if [ "$CURRENT" -ge "$MANIFEST_COUNT" ]; then
    echo "=== reached target ($CURRENT/$MANIFEST_COUNT), done: $(date) ==="
    break
  fi

  if [ "$CURRENT" -eq "$PREV_COUNT_AT_RESTART" ]; then
    echo "[watchdog] zero progress since last restart (still at $CURRENT) -- auto-skipping the stuck domain"
    skip_next_undone_domain
    CURRENT=$(wc -l < output/widgets_extended.jsonl 2>/dev/null || echo 0)
  fi
  PREV_COUNT_AT_RESTART=$CURRENT

  python3 -u 02c_detect_widgets_extended.py >> output/detect_run_extended.log 2>&1 &
  CRAWLER_PID=$!
  echo "[watchdog] launched crawler pid=$CRAWLER_PID at $(date), starting from count=$CURRENT"

  LAST_COUNT=-1
  LAST_PROGRESS_TIME=$(date +%s)
  while kill -0 "$CRAWLER_PID" 2>/dev/null; do
    sleep "$CHECK_EVERY"
    NOW_COUNT=$(wc -l < output/widgets_extended.jsonl 2>/dev/null || echo 0)
    NOW_TIME=$(date +%s)
    if [ "$NOW_COUNT" -gt "$LAST_COUNT" ]; then
      LAST_COUNT=$NOW_COUNT
      LAST_PROGRESS_TIME=$NOW_TIME
    else
      STALLED_FOR=$(( NOW_TIME - LAST_PROGRESS_TIME ))
      if [ "$STALLED_FOR" -ge "$STALL_SECONDS" ]; then
        echo "[watchdog] STALLED for ${STALLED_FOR}s at count=$NOW_COUNT ($(date)) -- killing and restarting"
        pkill -9 -f "02c_detect_widgets_extended.py" 2>/dev/null
        pkill -9 -f "playwright/driver" 2>/dev/null
        sleep 3
        break
      fi
    fi
  done

  if ! kill -0 "$CRAWLER_PID" 2>/dev/null; then
    wait "$CRAWLER_PID" 2>/dev/null
    EXIT_CODE=$?
    CURRENT=$(wc -l < output/widgets_extended.jsonl 2>/dev/null || echo 0)
    echo "[watchdog] crawler exited (code=$EXIT_CODE) at count=$CURRENT, $(date)"
  fi
done

echo "=== watchdog finished: $(date) ==="
