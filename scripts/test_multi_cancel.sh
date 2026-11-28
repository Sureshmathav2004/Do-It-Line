#!/usr/bin/env bash
# Two callers at once (pothole + street light), then a cancel mid-task.
cd "$(dirname "$0")/.."
U=$(grep ^PUBLIC_URL= .env | cut -d= -f2)
timeline() { python -c "
import db,sys
c=db.conn(); t=c.execute('select * from tasks where id=?',('$1',)).fetchone()
print(f'  [{t[\"type\"]}] status={t[\"status\"]} ref={t[\"reference\"]}')
for e in c.execute('select at,kind,text from events where task_id=? order by at, rowid',('$1',)):
    print(f'     {round(e[\"at\"]-t[\"started_at\"]):>4}s [{e[\"kind\"]}] {e[\"text\"][:110]}')"; }

echo "=== Two callers at the same time"
ANSWER=Yes bash scripts/run_form.sh '{"task_type":"pothole","street":"Elm Road","postcode":"EL1 2AB","description":"Outside number 14"}' > /tmp/a.txt 2>&1 &
sleep 2
ANSWER="Completely out" bash scripts/run_form.sh '{"task_type":"street_light","street":"Oak Lane","postcode":"EL2 3CD","description":"Outside number 3"}' > /tmp/b.txt 2>&1 &
wait
A=$(head -1 /tmp/a.txt | cut -d' ' -f2); B=$(head -1 /tmp/b.txt | cut -d' ' -f2)
tail -1 /tmp/a.txt | cut -c1-160; timeline $A
tail -1 /tmp/b.txt | cut -c1-160; timeline $B

echo "=== Cancel mid-task"
T=$(curl -s -X POST $U/tools/start_task -H "Content-Type: application/json" -d '{"task_type":"fly_tipping","street":"Elm Road","postcode":"EL1 2AB","description":"Two bags"}' | python -c "import sys,json;print(json.load(sys.stdin)['task_id'])")
sleep 45
echo "  caller: never mind, cancel that"
curl -s -X POST $U/tools/cancel_task -H "Content-Type: application/json" -d "{\"task_id\":\"$T\"}"; echo
sleep 20
curl -s -X POST $U/tools/check_task -H "Content-Type: application/json" -d "{\"task_id\":\"$T\"}"; echo
timeline $T
