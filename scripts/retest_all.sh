#!/usr/bin/env bash
# Regression run of the form tasks on the current flow, including a forced session loss.
cd "$(dirname "$0")/.."
U=$(grep ^PUBLIC_URL= .env | cut -d= -f2)
show() { curl -s localhost:8000/api/live | python -c "
import sys,json; j=json.load(sys.stdin)
for e in j['events']:
    if e['kind'] in ('ask','answer','retry','ok','fail','done'): print(f\"   {e['t']:>4}s [{e['kind']}] {e['text'][:150]}\")"; }

echo "=== 1. Missed bin, browser session killed while waiting for the caller (tests retry 2)"
T=$(curl -s -X POST $U/tools/start_task -H "Content-Type: application/json" -d '{"task_type":"missed_bin","postcode":"EL1 2AB","house_number":"12","bin_type":"Recycling"}' | python -c "import sys,json;print(json.load(sys.stdin)['task_id'])")
killed=0; prevq=""; t0=$(date +%s)
while true; do
  r=$(curl -s -X POST $U/tools/check_task -H "Content-Type: application/json" -d "{\"task_id\":\"$T\"}")
  s=$(echo "$r" | python -c "import sys,json;print(json.load(sys.stdin)['status'])")
  q=$(echo "$r" | python -c "import sys,json;print(json.load(sys.stdin).get('question') or '')")
  if [ "$s" = needs_input ] && [ "$q" != "$prevq" ]; then
    if [ $killed = 0 ]; then
      python -c "import os,db,h_runner as H
for l in open('.env',encoding='utf-8'):
    if '=' in l and not l.startswith('#'): k,v=l.strip().split('=',1); os.environ.setdefault(k,v)
sid=db.conn().execute('select h_doer_session from tasks where id=?',('$T',)).fetchone()[0]; H.close(sid); print('   (killed H session', sid[:8], ')')"
      killed=1; sleep 5
    fi
    case "$q" in *ubmit*) A="Yes, send it";; *) A="Yes";; esac
    curl -s -X POST $U/tools/answer_task -H "Content-Type: application/json" -d "{\"task_id\":\"$T\",\"answer\":\"$A\"}" >/dev/null; prevq="$q"
  fi
  case "$s" in done|failed) echo "   $(( $(date +%s)-t0 ))s -> $s"; break;; esac
  [ $(( $(date +%s)-t0 )) -gt 480 ] && break; sleep 3
done
show

echo "=== 2. Pothole"
ANSWER=Yes bash scripts/run_form.sh '{"task_type":"pothole","street":"Elm Road","postcode":"EL1 2AB","description":"Outside number 14"}' | tail -1 | cut -c1-200
show

echo "=== 3. Bulky waste (picks first date offered)"
bash scripts/run_form.sh '{"task_type":"bulky_waste","postcode":"EL1 2AB","house_number":"12","items":"an old sofa"}' | tail -1 | cut -c1-200
show
