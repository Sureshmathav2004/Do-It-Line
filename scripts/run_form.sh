#!/usr/bin/env bash
# Run a form task end to end as a scripted caller. Answers: confirmations -> yes, dates -> first option, other questions -> $ANSWER (default "No").
# Usage: scripts/run_form.sh '<start_task JSON>'
cd "$(dirname "$0")/.."
U=$(grep ^PUBLIC_URL= .env | cut -d= -f2)
T=$(curl -s -X POST "$U/tools/start_task" -H "Content-Type: application/json" -d "$1" | python -c "import sys,json;print(json.load(sys.stdin)['task_id'])")
echo "task $T"; t0=$(date +%s); prevq=""
while true; do
  r=$(curl -s -X POST "$U/tools/check_task" -H "Content-Type: application/json" -d "{\"task_id\":\"$T\"}")
  s=$(echo "$r" | python -c "import sys,json;print(json.load(sys.stdin)['status'])")
  q=$(echo "$r" | python -c "import sys,json;print(json.load(sys.stdin).get('question') or '')")
  if [ "$s" = needs_input ] && [ "$q" != "$prevq" ]; then
    echo "$(( $(date +%s)-t0 ))s ASK: $q"
    case "$q" in *ubmit*) A="Yes, send it";; *date*) A=$(echo "$q" | grep -oE "(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday) [0-9]+ [A-Za-z]+" | head -1);; *) A="${ANSWER:-No}";; esac
    echo "   caller: $A"
    curl -s -X POST "$U/tools/answer_task" -H "Content-Type: application/json" -d "{\"task_id\":\"$T\",\"answer\":\"$A\"}" >/dev/null
    prevq="$q"
  fi
  case "$s" in done|failed) echo "$(( $(date +%s)-t0 ))s $r" | cut -c1-240; break;; esac
  [ $(( $(date +%s)-t0 )) -gt 480 ] && break
  sleep 3
done
