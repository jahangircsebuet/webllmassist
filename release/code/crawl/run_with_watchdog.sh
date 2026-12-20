#!/bin/bash
# Runs 02_detect_widgets.py with a progress-stall watchdog: if
# output/widgets.jsonl hasn't grown in STALL_SECONDS, kill the crawler and
# restart it (it resumes from where it left off via the "done" set in
# 02_detect_widgets.py). Loops until the manifest's domain count is reached.
set -u
cd "$(dirname "$0")"
MANIFEST_COUNT=$(wc -l < data/domain_manifest.jsonl)
STALL_SECONDS=180
CHECK_EVERY=20

echo "=== watchdog started: $(date), target=$MANIFEST_COUNT domains ==="

while true; do
  CURRENT=$(wc -l < output/widgets.jsonl 2>/dev/null || echo 0)
  if [ "$CURRENT" -ge "$MANIFEST_COUNT" ]; then
    echo "=== reached target ($CURRENT/$MANIFEST_COUNT), done: $(date) ==="
    break
  fi

  python3 -u 02_detect_widgets.py >> output/detect_run.log 2>&1 &
  CRAWLER_PID=$!
  echo "[watchdog] launched crawler pid=$CRAWLER_PID at $(date)"

  LAST_COUNT=-1
  LAST_PROGRESS_TIME=$(date +%s)
  while kill -0 "$CRAWLER_PID" 2>/dev/null; do
    sleep "$CHECK_EVERY"
    NOW_COUNT=$(wc -l < output/widgets.jsonl 2>/dev/null || echo 0)
    NOW_TIME=$(date +%s)
    if [ "$NOW_COUNT" -gt "$LAST_COUNT" ]; then
      LAST_COUNT=$NOW_COUNT
      LAST_PROGRESS_TIME=$NOW_TIME
    else
      STALLED_FOR=$(( NOW_TIME - LAST_PROGRESS_TIME ))
      if [ "$STALLED_FOR" -ge "$STALL_SECONDS" ]; then
        echo "[watchdog] STALLED for ${STALLED_FOR}s at count=$NOW_COUNT ($(date)) -- killing and restarting"
        pkill -9 -f "02_detect_widgets.py" 2>/dev/null
        pkill -9 -f "playwright/driver" 2>/dev/null
        sleep 3
        break
      fi
    fi
  done

  if ! kill -0 "$CRAWLER_PID" 2>/dev/null; then
    wait "$CRAWLER_PID" 2>/dev/null
    EXIT_CODE=$?
    CURRENT=$(wc -l < output/widgets.jsonl 2>/dev/null || echo 0)
    echo "[watchdog] crawler exited (code=$EXIT_CODE) at count=$CURRENT, $(date)"
  fi
done

echo "=== watchdog finished: $(date) ==="
