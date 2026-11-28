#!/usr/bin/env bash
# Simulate a caller for a task: polls check_task, answers "Yes" to any question, stops at done/failed.
# Usage: scripts/sim_call.sh <task_id> [public_url]
T=$1; U=${2:-$(grep ^PUBLIC_URL= "$(dirname "$0")/../.env" | cut -d= -f2)}
t0=$(date +%s); answered=0
while true; do
  r=$(curl -s -X POST "$U/tools/check_task" -H "Content-Type: application/json" -d "{\"task_id\":\"$T\"}")
  s=$(echo "$r" | python -c "import sys,json;print(json.load(sys.stdin).get('status'))")
  echo "$(( $(date +%s)-t0 ))s $r"
  if [ "$s" = needs_input ] && [ $answered = 0 ]; then
    curl -s -X POST "$U/tools/answer_task" -H "Content-Type: application/json" -d "{\"task_id\":\"$T\",\"answer\":\"Yes\"}" >/dev/null
    echo "  -> caller answered Yes"; answered=1
  fi
  { [ "$s" = done ] || [ "$s" = failed ]; } && break
  [ $(( $(date +%s)-t0 )) -gt 600 ] && break
  sleep 8
done
