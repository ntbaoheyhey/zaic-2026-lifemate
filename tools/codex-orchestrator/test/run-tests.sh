#!/usr/bin/env bash
# Proves orch-lifemate.py with the fake codex. Usage: bash test/run-tests.sh
set -u
HERE=$(cd "$(dirname "$0")" && pwd); ORCH="$HERE/../orch-lifemate.py"
W=$(mktemp -d); mkdir -p "$W/bin"; cp "$HERE/codex" "$W/bin/codex"; chmod +x "$W/bin/codex"  # project mount may be noexec
export CODEX_BIN="$W/bin/codex"
export PATH="$W/bin:$PATH" POLL=1 RATE_BASE=1 RATE_MAX=2 WAIT_MIN=1 NO_CAFFEINATE=1
PASS=0; FAILN=0
ok(){ if eval "$2"; then echo "  ok   $1"; PASS=$((PASS+1)); else echo "  FAIL $1"; FAILN=$((FAILN+1)); fi; }
newrepo(){ R="$W/$1"; mkdir -p "$R"; git -C "$R" init -q; git -C "$R" config user.email t@t; git -C "$R" config user.name t
  echo x > "$R/work.txt"; git -C "$R" add .; git -C "$R" commit -qm init; export REPO="$R" ORCH_HOME="$R/.codex-orchestrator" FAKE_STATE="$W/$1-fake"; H="$ORCH_HOME"; }
q(){ python3 -c "import json,sys;q=json.load(open('$H/queue.json'));s=json.load(open('$H/state.json'));print(eval(sys.argv[1]))" "$1"; }

echo "S1 planner -> worker/verifier -> follow-up -> retry -> corrective -> WAITING -> audit gap -> COMPLETED"
newrepo s1; python3 "$ORCH" init >/dev/null
FAKE_AUDIT=gap_then_complete python3 "$ORCH" run --exit-when-done > "$W/s1.out" 2>&1; rc=$?
ok "exit 0" "[ $rc = 0 ]"
ok "status COMPLETED" "[ $(q "s['status']") = COMPLETED ]"
ok "planner task without criteria rejected" "grep -q 'missing title/criteria' $H/logs/orchestrator.log"
ok "follow-up added, no-link follow-up rejected" "grep -q 'follow-up of' $H/queue.json && grep -q 'no goal_link' $H/logs/orchestrator.log"
ok "failonce retried with feedback then done" "[ $(q "[t['attempts'] for t in q['tasks'] if 'failonce' in t['title']][0]") = 1 ]"
ok "corrective task added and parent depends on it" "[ $(q "len([t for t in q['tasks'] if t['title'].startswith('prereq')])") = 1 ] && [ $(q "[len(t['depends_on']) for t in q['tasks'] if 'corrective' in t['title']][0]") = 1 ]"
ok "WAITING not counted as attempt" "grep -q 'WAITING' $H/logs/orchestrator.log && [ $(q "[t['attempts'] for t in q['tasks'] if 'wait' in t['title']][0]") = 0 ]"
ok "all tasks done" "[ $(q "all(t['status']=='done' for t in q['tasks'])") = True ]"
ok "final-audit.md written" "[ -f $H/final-audit.md ]"
ok "state dir in .git/info/exclude" "grep -q '/.codex-orchestrator/' $REPO/.git/info/exclude && [ -z \"\$(git -C $REPO status --porcelain | grep codex-orch)\" ]"
ok "lock released" "[ ! -f $H/lock.pid ]"

echo "S2 STUCK task blocked + dependents blocked; auditor complete but blocked -> NEEDS_REVIEW"
newrepo s2; cat > "$W/seed2.json" <<J
{"tasks":[{"title":"normal one","acceptance_criteria":["c"],"priority":"P0"},
{"title":"broken [stuck]","acceptance_criteria":["c"],"priority":"P0"},
{"title":"after broken","acceptance_criteria":["c"],"depends_on":["broken [stuck]"]},
{"title":"needs user [blocked]","acceptance_criteria":["c"]}]}
J
python3 "$ORCH" init --seed "$W/seed2.json" >/dev/null
FAKE_AUDIT=complete python3 "$ORCH" run --exit-when-done > "$W/s2.out" 2>&1; rc=$?
ok "exit 2" "[ $rc = 2 ]"
ok "NEEDS_REVIEW, not COMPLETED" "[ $(q "s['status']") = NEEDS_REVIEW ]"
ok "stuck detected by same failure + unchanged repo after 2 attempts" "grep -q 'STUCK: same failure and repo unchanged' $H/queue.json && [ $(q "[t['attempts'] for t in q['tasks'] if 'stuck' in t['title']][0]") = 2 ]"
ok "dependent blocked" "[ $(q "[t['status'] for t in q['tasks'] if t['title']=='after broken'][0]") = blocked ]"
ok "worker BLOCKED honoured" "[ $(q "[t['status'] for t in q['tasks'] if 'blocked]' in t['title']][0]") = blocked ]"
ok "review.md lists blocked tasks" "grep -q 'broken \[stuck\]' $H/review.md"

echo "S3 auditor repeats the same gaps -> NEEDS_REVIEW"
newrepo s3; echo '{"tasks":[{"title":"t","acceptance_criteria":["c"]}]}' > "$W/seed3.json"
python3 "$ORCH" init --seed "$W/seed3.json" >/dev/null
FAKE_AUDIT=same_gaps python3 "$ORCH" run --exit-when-done > "$W/s3.out" 2>&1; rc=$?
ok "exit 2 with same-gaps reason" "[ $rc = 2 ] && grep -q 'same gaps again' $H/review.md"

echo "S4 rate limit backoff (not an attempt) + inbox + kill -9 mid-run + resume"
newrepo s4; echo '{"tasks":[{"title":"limited [rate]","acceptance_criteria":["c"]},{"title":"busy verifier [capacity]","acceptance_criteria":["c"]},{"title":"long [slow]","acceptance_criteria":["c"]}]}' > "$W/seed4.json"
python3 "$ORCH" init --seed "$W/seed4.json" >/dev/null
echo "- [ ] user extra task" >> "$H/inbox.md"
FAKE_SLOW=6 FAKE_AUDIT=complete python3 "$ORCH" run --exit-when-done > "$W/s4a.out" 2>&1 & OP=$!
for i in $(seq 1 40); do grep -q 'worker T003' "$H/logs/orchestrator.log" 2>/dev/null && break; sleep 0.5; done; sleep 1
kill -9 $OP; wait $OP 2>/dev/null
ok "killed while T003 running" "[ $(q "[t['status'] for t in q['tasks'] if t['id']=='T003'][0]") = running ]"
ok "verifier capacity error: retried verify only, not an attempt" "[ $(q "[t['attempts'] for t in q['tasks'] if 'capacity' in t['title']][0]") = 0 ] && [ $(q "[t['status'] for t in q['tasks'] if 'capacity' in t['title']][0]") = done ] && [ $(grep -c 'worker T002' $H/logs/orchestrator.log) = 1 ]"
ok "inbox line marked and queued as P0" "grep -q '\[>\] user extra task' $H/inbox.md && [ $(q "[t['priority'] for t in q['tasks'] if t['title']=='user extra task'][0]") = P0 ]"
ok "rate limit not counted" "grep -q 'rate limit / capacity error; sleeping' $H/logs/orchestrator.log && [ $(q "[t['attempts'] for t in q['tasks'] if 'rate' in t['title']][0]") = 0 ]"
FAKE_SLOW=0 FAKE_AUDIT=complete python3 "$ORCH" run --exit-when-done > "$W/s4b.out" 2>&1; rc=$?
ok "resume: running -> pending logged" "grep -q 'resume: T003 running -> pending' $H/logs/orchestrator.log"
ok "resume finishes COMPLETED (stale lock of dead pid ignored)" "[ $rc = 0 ] && [ $(q "s['status']") = COMPLETED ]"

echo "S5 second instance refused while one runs; STOP flag and SIGTERM stop after the current step"
newrepo s5; echo '{"tasks":[{"title":"a [slow]","acceptance_criteria":["c"]},{"title":"b [slow]","acceptance_criteria":["c"]}]}' > "$W/seed5.json"
python3 "$ORCH" init --seed "$W/seed5.json" >/dev/null
FAKE_SLOW=3 python3 "$ORCH" run > "$W/s5.out" 2>&1 & OP=$!
for i in $(seq 1 40); do grep -q 'worker T001' "$H/logs/orchestrator.log" 2>/dev/null && break; sleep 0.25; done
python3 "$ORCH" run > /dev/null 2>&1; ok "second instance exits 3" "[ $? = 3 ]"
kill -TERM $OP; wait $OP; rc=$?
ok "SIGTERM: T001 finished its step, T002 untouched" "[ $(q "[t['status'] for t in q['tasks'] if t['id']=='T001'][0]") = done ] && [ $(q "[t['status'] for t in q['tasks'] if t['id']=='T002'][0]") = pending ]"
touch "$H/STOP"; python3 "$ORCH" run > "$W/s5b.out" 2>&1
ok "STOP file: exits without running codex" "! grep -q 'worker T002' $H/logs/orchestrator.log"

echo "S6 global: MAX_CONSEC_FAIL and MAX_RUNS -> NEEDS_REVIEW exit 2"
newrepo s6; echo '{"tasks":[{"title":"x1 [stuck]","acceptance_criteria":["c"]},{"title":"x2 [stuck]","acceptance_criteria":["c"]},{"title":"x3 [stuck]","acceptance_criteria":["c"]},{"title":"x4","acceptance_criteria":["c"]}]}' > "$W/seed6.json"
python3 "$ORCH" init --seed "$W/seed6.json" >/dev/null
MAX_CONSEC_FAIL=6 python3 "$ORCH" run --exit-when-done > "$W/s6.out" 2>&1; rc=$?
ok "6 consecutive FAILs -> exit 2" "[ $rc = 2 ] && grep -q '6 consecutive failures' $H/review.md"
newrepo s7; python3 "$ORCH" init --seed "$W/seed6.json" >/dev/null
MAX_RUNS=3 python3 "$ORCH" run --exit-when-done > "$W/s7.out" 2>&1; rc=$?
ok "MAX_RUNS 3 -> exit 2" "[ $rc = 2 ] && grep -q 'MAX_RUNS 3' $H/review.md && [ $(q "s['runs']") = 3 ]"

echo "S8 always-on mode polls inbox after COMPLETED and resumes work"
newrepo s8; echo '{"tasks":[{"title":"only","acceptance_criteria":["c"]}]}' > "$W/seed8.json"
python3 "$ORCH" init --seed "$W/seed8.json" >/dev/null
FAKE_AUDIT=complete python3 "$ORCH" run > "$W/s8.out" 2>&1 & OP=$!
for i in $(seq 1 40); do grep -q COMPLETED "$H/logs/orchestrator.log" 2>/dev/null && break; sleep 0.25; done
echo "- [ ] late request" >> "$H/inbox.md"
for i in $(seq 1 40); do [ "$(q "[t['status'] for t in q['tasks'] if t['title']=='late request'][0] if any(t['title']=='late request' for t in q['tasks']) else ''")" = done ] && break; sleep 0.25; done
touch "$H/STOP"; wait $OP
ok "inbox task after COMPLETED done and re-audited" "[ $(q "[t['status'] for t in q['tasks'] if t['title']=='late request'][0]") = done ] && [ $(q "s['audits']") = 2 ]"

echo "S9 not_before keeps validation pending; unrelated work remains ready"
newrepo s9
python3 - "$ORCH" <<'PYTEST'
import importlib.util
import sys
from datetime import datetime
spec = importlib.util.spec_from_file_location("orch_under_test", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
st = m.Store()
future = "2099-11-13T00:00:00+07:00"
st.add([{"title": "validation", "acceptance_criteria": ["one audio run"], "goal_link": "criterion 6", "priority": "P0", "not_before": future}], "seed", False, 1)
assert m.ready(st) is None
st.save()
st = m.Store()
assert st.tasks[0]["not_before"] == datetime.fromisoformat(future).timestamp()
st.add([{"title": "CPU docs", "acceptance_criteria": ["documented"], "goal_link": "criterion 7", "priority": "P1"}], "seed", False, 1)
assert m.ready(st)["title"] == "CPU docs"
st.tasks[0]["not_before"] = m.now() - 1
assert m.ready(st)["title"] == "validation"
PYTEST
ok "future date persisted, timezone respected, eligible CPU work continues" "[ $? = 0 ]"

echo "S10 STOP_AT prevents any worker start after freeze"
newrepo s10
echo '{"tasks":[{"title":"future work","acceptance_criteria":["c"]}]}' > "$W/seed10.json"
python3 "$ORCH" init --seed "$W/seed10.json" >/dev/null
STOP_AT=2000-01-01T00:00:00+07:00 python3 "$ORCH" run --exit-when-done > "$W/s10.out" 2>&1; rc=$?
ok "expired STOP_AT exits2 with zero codex runs" "[ $rc = 2 ] && [ $(q "s['runs']") = 0 ] && [ $(q "q['tasks'][0]['status']") = pending ]"

echo; echo "RESULT: $PASS passed, $FAILN failed  (work dir $W)"; [ $FAILN = 0 ]
