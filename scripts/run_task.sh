#!/usr/bin/env bash
# Start a task through the voice-tool endpoint, act as the caller (answers "Yes"), print progress and the result.
# Usage: scripts/run_task.sh bin_day|missed_bin [postcode] [house] [street]
cd "$(dirname "$0")/.."
U=$(grep ^PUBLIC_URL= .env | cut -d= -f2)
T=$(curl -s -X POST "$U/tools/start_task" -H "Content-Type: application/json" \
  -d "{\"task_type\":\"$1\",\"postcode\":\"${2:-EL1 2AB}\",\"house_number\":\"${3:-12}\",\"street\":\"${4:-}\",\"bin_type\":\"Recycling\"}" \
  | python -c "import sys,json;print(json.load(sys.stdin)['task_id'])")
echo "task $T"; prev=""; t0=$(date +%s); answered=0
while true; do
  r=$(curl -s -X POST "$U/tools/check_task" -H "Content-Type: application/json" -d "{\"task_id\":\"$T\"}")
  s=$(echo "$r" | python -c "import sys,json;d=json.load(sys.stdin);print(d['status'],'|',d.get('say') or d.get('question') or d.get('result') or '')")
  [ "$s" != "$prev" ] && echo "$(( $(date +%s)-t0 ))s $s"; prev=$s
  case "$s" in
    needs_input*) [ $answered = 0 ] && curl -s -X POST "$U/tools/answer_task" -H "Content-Type: application/json" -d "{\"task_id\":\"$T\",\"answer\":\"Yes\"}" >/dev/null && echo "  -> caller: Yes" && answered=1;;
    done*|failed*) break;;
  esac
  [ $(( $(date +%s)-t0 )) -gt 480 ] && break
  sleep 2
done
python -c "
import db; r=db.conn().execute('select used_route,nav_seconds,agent_seconds from tasks where id=?',('$T',)).fetchone(); print('used_memory',bool(r[0]),'| find_form_s',r[1],'| agent_s',r[2])"
