#!/usr/bin/env bash
# Run form tasks back to back and summarise retries/nudges per task.
# Usage: scripts/batch.sh ['answer|{start_task json}' ...]   (default: all four form tasks)
cd "$(dirname "$0")/.."
summary() { python -c "
import db
c=db.conn(); t=c.execute('select * from tasks where id=?',('$1',)).fetchone()
ev=[dict(e) for e in c.execute('select at,kind,text from events where task_id=? order by at, rowid',('$1',))]
n=sum(e['kind']=='nudge' for e in ev); r=sum(e['kind']=='retry' for e in ev)
print(f'  {t[\"type\"]:12} {t[\"status\"]:9} ref={t[\"reference\"]}  total={round((t[\"finished_at\"] or 0)-t[\"started_at\"])}s  nudges={n} retries={r}')
for e in ev:
    if e['kind'] in ('nudge','retry'): print(f'     {round(e[\"at\"]-t[\"started_at\"]):>4}s [{e[\"kind\"]}] {e[\"text\"]}')"; }
if [ $# -eq 0 ]; then
  set -- \
    'Yes|{"task_type":"missed_bin","postcode":"EL1 2AB","house_number":"12","bin_type":"Recycling"}' \
    'No|{"task_type":"bulky_waste","postcode":"EL1 2AB","house_number":"12","items":"a fridge"}' \
    'Yes|{"task_type":"pothole","street":"Elm Road","postcode":"EL1 2AB","description":"Outside number 20"}' \
    'Not sure|{"task_type":"fly_tipping","street":"Elm Road","postcode":"EL1 2AB","description":"Old tyres"}'
fi
for job in "$@"; do
  ans="${job%%|*}"; body="${job#*|}"
  ANSWER="$ans" bash scripts/run_form.sh "$body" > /tmp/run.txt 2>&1
  T=$(head -1 /tmp/run.txt | cut -d' ' -f2 | tr -d '\r')
  summary "$T"
done
