#!/bin/bash
# Sửa lỗi "model at capacity" bị tính là FAIL: đợi bước hiện tại xong, thay script, gỡ chặn T002 + task phụ thuộc, chạy lại.
Z=/Users/bao/Documents/ChatGPT/zaic; H=$Z/.codex-orchestrator; S=$H/src
touch "$H/STOP"; echo "Đã đặt STOP. Đợi Worker/Verifier hiện tại xong (có thể vài chục phút), đừng tắt Terminal..."
while [ -f "$H/lock.pid" ] && kill -0 "$(cat "$H/lock.pid")" 2>/dev/null; do sleep 20; done
echo "Orchestrator đã dừng."
cp "$S/orch-lifemate.py" "$S/unused/orch-lifemate.before-capacity-fix.py.txt" 2>/dev/null
[ -f "$S/orch-lifemate.py.new" ] && mv "$S/orch-lifemate.py.new" "$S/orch-lifemate.py"
python3 - "$H" <<'PY'
import json, os, sys
H = sys.argv[1]
def save(p, o):
    json.dump(o, open(p + ".tmp", "w"), indent=1, ensure_ascii=False); os.replace(p + ".tmp", p)
q = json.load(open(f"{H}/queue.json")); s = json.load(open(f"{H}/state.json"))
for t in q["tasks"]:
    if t["id"] == "T002" and t["status"] == "blocked":
        prev = f"{H}/results/T002.json.prev9"
        if os.path.exists(prev) and not os.path.exists(f"{H}/results/T002.json"):
            os.replace(prev, f"{H}/results/T002.json")
        t["result"] = json.load(open(f"{H}/results/T002.json"))
        t.update(status="pending", verify_only=True, attempts=0, feedback="", sig_streak=0)
        for k in ("blocked_reason", "last_sig", "last_fp"):
            t.pop(k, None)
        print("T002 -> pending (chỉ chạy lại Verifier)")
for t in q["tasks"]:
    if t["status"] == "blocked" and t.get("blocked_reason") == "dependency blocked":
        t["status"] = "pending"; t.pop("blocked_reason", None); print(t["id"], "-> pending")
s["consec_fail"] = 0; s["transient_streak"] = 0; s["rate_sleep"] = 0
save(f"{H}/queue.json", q); save(f"{H}/state.json", s)
PY
rm -f "$H/STOP"; cd "$S" && REPO=$Z CODEX_FLAGS='--dangerously-bypass-approvals-and-sandbox' STOP_AT=2026-11-16T00:00:00+07:00 nohup python3 orch-lifemate.py run >> "$H/orch.out" 2>&1 &
sleep 3; REPO=$Z python3 "$S/orch-lifemate.py" status | head -4
