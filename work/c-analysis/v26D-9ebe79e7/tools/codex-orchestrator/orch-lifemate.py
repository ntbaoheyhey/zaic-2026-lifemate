#!/usr/bin/env python3
"""Codex orchestrator for LifeMate (ZAIC 2026). Python stdlib only.

Each role (planner, worker, verifier, auditor) is a NEW `codex exec` process,
run strictly one at a time. Memory lives on disk in ORCH_HOME; Codex never
edits queue.json, it writes JSON files that this script validates and merges.

  python3 orch-lifemate.py init --seed seed.json [--goal GOAL.md]
  python3 orch-lifemate.py run [--exit-when-done]
  python3 orch-lifemate.py status
  touch $ORCH_HOME/STOP            # stop after the current step

Exit codes of `run`: 0 completed/stopped, 2 needs review, 3 already running.
"""

import hashlib
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

E = os.environ.get
REPO = os.path.abspath(E("REPO", os.getcwd()))
HOME = os.path.abspath(E("ORCH_HOME", os.path.join(REPO, ".codex-orchestrator")))
CODEX = E("CODEX_BIN", "codex")
FLAGS = shlex.split(E("CODEX_FLAGS", "-s workspace-write --approve-for-me"))
MAX_RUNS = int(E("MAX_RUNS", "600"))
MAX_HOURS = float(E("MAX_HOURS", "0"))  # 0 = no limit
STOP_AT = E("STOP_AT", "")  # ISO time, e.g. 2026-11-16T00:00:00+07:00
RUN_TIMEOUT = int(E("RUN_TIMEOUT", "5400"))
POLL = int(E("POLL", "60"))
HARD_ATTEMPTS = int(E("HARD_ATTEMPTS", "10"))
MAX_CONSEC_FAIL = int(E("MAX_CONSEC_FAIL", "6"))
RATE_BASE = int(E("RATE_BASE", "120"))
RATE_MAX = int(E("RATE_MAX", "3600"))
WAIT_DEFAULT = int(E("WAIT_DEFAULT", "1800"))  # worker WAITING on a model job
WAIT_MIN = int(E("WAIT_MIN", "300"))
WAIT_MAX_HOURS = float(E("WAIT_MAX_HOURS", "30"))
MAX_AUTO_OPEN, MAX_FOLLOWUPS, MAX_CORRECTIVE, MAX_BATCH = 8, 3, 3, 8
PRIOS = ("P0", "P1", "P2", "P3")
# transient service errors: back off and retry, never counted as a task attempt
RATE_RE = re.compile(
    r"429|too many requests|rate.?limit|usage limit|quota|at capacity|overloaded|temporarily"
    r"|try again|503|502|service unavailable|stream disconnected|reconnecting",
    re.IGNORECASE,
)
MAX_TRANSIENT = int(E("MAX_TRANSIENT", "24"))

P = lambda *a: os.path.join(HOME, *a)
STOPPING = False


def now():
    return time.time()


def stamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg):
    line = f"[{stamp()}] {msg}"
    print(line, flush=True)
    os.makedirs(P("logs"), exist_ok=True)
    with open(P("logs", "orchestrator.log"), "a") as f:
        f.write(line + "\n")


def write_atomic(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def jload(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def jsave(path, obj):
    write_atomic(path, json.dumps(obj, indent=1, ensure_ascii=False) + "\n")


def norm(title):
    return re.sub(r"\s+", " ", re.sub(r"[^\w]+", " ", str(title).lower())).strip()


def git(*args):
    r = subprocess.run(
        ["git", "-C", REPO, *args], capture_output=True, text=True, check=False
    )
    return r.stdout.strip()


def fingerprint():
    """git HEAD + status, ignoring the orchestrator's own directory."""
    rel = os.path.relpath(HOME, REPO)
    status = [
        l
        for l in git("status", "--porcelain", "--untracked-files=all").splitlines()
        if not l[3:].startswith(rel)
    ]
    return hashlib.sha1(
        (git("rev-parse", "HEAD") + "\n" + "\n".join(status)).encode()
    ).hexdigest()[:12]


class Store:
    def __init__(self):
        self.q = jload(P("queue.json"), {"tasks": [], "next_id": 1})
        self.s = jload(P("state.json"), {})
        self.s.setdefault("status", "RUNNING")
        for k in ("runs", "audits", "consec_fail", "done_since_audit", "rate_sleep"):
            self.s.setdefault(k, 0)
        self.s.setdefault("planned", False)
        self.s.setdefault("last_gaps", [])

    def save(self):
        jsave(P("queue.json"), self.q)
        jsave(P("state.json"), self.s)

    @property
    def tasks(self):
        return self.q["tasks"]

    def get(self, tid):
        return next((t for t in self.tasks if t["id"] == tid), None)

    def resolve(self, ref):
        if ref is None:
            return None
        t = self.get(str(ref)) or next(
            (t for t in self.tasks if norm(t["title"]) == norm(ref)), None
        )
        return t["id"] if t else None

    def add(self, items, source, auto, cap, parent=None, require_link=True):
        """Validate and merge proposed tasks. Returns list of new ids."""
        added = []
        for it in (items or [])[:cap]:
            if not isinstance(it, dict):
                continue
            title = str(it.get("title", "")).strip()
            crit = [
                str(c) for c in (it.get("acceptance_criteria") or []) if str(c).strip()
            ]
            link = str(it.get("goal_link", "")).strip()
            why = f"source={source}"
            if not title or not crit:
                log(f"reject task from {source}: missing title/criteria")
                continue
            if require_link and not link:
                log(f"reject '{title[:60]}' from {source}: no goal_link")
                continue
            if any(norm(t["title"]) == norm(title) for t in self.tasks):
                log(f"reject '{title[:60]}' from {source}: duplicate title")
                continue
            open_auto = sum(
                1
                for t in self.tasks
                if t.get("auto") and t["status"] in ("pending", "running")
            )
            if auto and open_auto >= MAX_AUTO_OPEN:
                log(
                    f"reject '{title[:60]}' from {source}: {MAX_AUTO_OPEN} auto tasks already open"
                )
                continue
            deps = [
                d for d in (self.resolve(x) for x in it.get("depends_on") or []) if d
            ]
            prio = it.get("priority") if it.get("priority") in PRIOS else "P2"
            tid = f"T{self.q['next_id']:03d}"
            self.q["next_id"] += 1
            nb = 0
            if it.get(
                "not_before"
            ):  # e.g. "2026-11-13T00:00:00+07:00": do not start earlier
                try:
                    nb = datetime.fromisoformat(str(it["not_before"])).timestamp()
                except ValueError:
                    log(f"ignore bad not_before for '{title[:60]}'")
            self.tasks.append(
                {
                    "id": tid,
                    "title": title,
                    "detail": str(it.get("detail", "")),
                    "acceptance_criteria": crit,
                    "depends_on": deps,
                    "priority": prio,
                    "status": "pending",
                    "attempts": 0,
                    "feedback": "",
                    "auto": auto,
                    "source": source,
                    "parent": parent,
                    "why": str(it.get("why", why)),
                    "goal_link": link,
                    "created": stamp(),
                    **({"not_before": nb} if nb else {}),
                }
            )
            added.append(tid)
        if added:
            log(f"queue +{added} from {source}")
        return added


def stop_requested():
    return STOPPING or os.path.exists(P("STOP"))


def nap(seconds):
    end = now() + seconds
    while now() < end and not stop_requested():
        time.sleep(min(1.0, max(0.0, end - now())))


def acquire_lock():
    pid = None
    try:
        pid = int(Path(P("lock.pid")).read_text().strip())
    except (OSError, ValueError):
        pass
    if pid and pid != os.getpid():
        try:
            os.kill(pid, 0)
            print(
                f"another orchestrator (pid {pid}) is running on {HOME}",
                file=sys.stderr,
            )
            sys.exit(3)
        except ProcessLookupError:
            pass
        except PermissionError:
            sys.exit(3)
    write_atomic(P("lock.pid"), str(os.getpid()))


def release_lock():
    try:
        if Path(P("lock.pid")).read_text().strip() == str(os.getpid()):
            os.remove(P("lock.pid"))
    except OSError:
        pass


# ---------------------------------------------------------------- prompts
SAFETY = """SAFETY (never cross; the repo AGENTS.md and research/lifemate/codex-mega-prompt-v3.md section 1 are binding):
- Contest rules: agent input never contains label, final_state or *_environment/ files; one ToolEnv per sample, no
  pick-best-of-N on the same sample; no human/model labelling; no external API at inference; LLM <5B and all inference
  models <6B (count real tensors); training/few-shot/trajectories ONLY from the original train partition;
  outputs/splits.json never changes; no hard-coded dev app/tool names/IDs/args (tests/test_no_dev_leak.py stays green).
- Held-out budgets: dev-B at most 6 uses in total (reserve + journal BEFORE running); validation at most 2 candidates,
  one audio run each, only at G5 (from 13/11). Read current counts in outputs/autopilot-state.json; never exceed them.
- No new models/datasets beyond configs/models.json; no downloads of new weights; no money spent; no Kaggle/cloud
  runs on the user's account (prepare notebooks + docs only); never submit to the contest portal.
- Git: branch codex/lifemate-autopilot only; never merge into main, never force-push,
  never rewrite history; use the single current draft PR into main from HANDOFF/state (the old PR is history). Never commit data, audio, weights, raw traces or secrets.
- Mac: ONLY ONE model/GPU job at a time (inference, ASR or training). Check PID + start time in state before
  launching. Long jobs (> ~20 min) MUST be launched detached with scripts/launch_job.py / detach_job.py and
  --resume, never in the foreground of this process. If the model slot is busy and the task needs it, or your
  own job is still running, write status WAITING (see below) and exit. Never kill a job you did not start.
- Never overwrite old experiment outputs; one factor per experiment; record every run in experiments.jsonl.
- Ports: if anything needs a local server use ports 8700-8799 only (other projects run on this Mac).
- Freeze: no model/controller change after 2026-11-15 23:59 Asia/Ho_Chi_Minh; after that only docs/bundle fixes.
- Over-limit work is SKIPPED (one line in HANDOFF "Da bo qua vi vuot gioi han"), not asked about.
NO subagents, workers, helpers, schedulers, automations or timers: you do the work yourself in this one process.
Quiet commands: `cmd > <logfile> 2>&1; echo exit=$?` then read only the exit code + tail -n 5 or bounded aggregate counts (at most 40 lines). Narrow
reads (grep, sed -n, head); never cat large files or dump traces. Python: .venv-full/bin/python, Ruff: .venv/bin/ruff,
tests need LIFEMATE_DATA_ROOT (see HANDOFF). Reply in English."""


def task_block(t):
    crit = "\n".join(f"- {c}" for c in t["acceptance_criteria"])
    return (
        f"TASK {t['id']} [{t['priority']}]: {t['title']}\nDetail: {t['detail']}\n"
        f"Acceptance criteria:\n{crit}\nGOAL link: {t.get('goal_link') or '-'}"
    )


def header(role, what):
    return (
        f"ROLE: {role} (fresh process, no memory). {what}\n"
        f"Orchestrator state dir: {HOME} (GOAL.md; queue.json is READ-ONLY for you; handoffs/, results/, verification/).\n"
        f"Repo: {REPO}. Read first: {P('GOAL.md')}, AGENTS.md, research/lifemate/HANDOFF.md (narrowly).\n"
        f"Current time: {datetime.now(timezone.utc).astimezone().isoformat(timespec='minutes')}.\n"
    )


def handoffs_for(st, t):
    lines = [
        f"- {P('handoffs', d + '.md')}"
        for d in t["depends_on"]
        if os.path.exists(P("handoffs", d + ".md"))
    ]
    if t.get("handoff_prev") and os.path.exists(P("handoffs", t["id"] + ".md")):
        lines.append(f"- {P('handoffs', t['id'] + '.md')} (your own earlier attempt)")
    return "\n".join(lines) or "- none"


def worker_prompt(st, t):
    out = P("results", t["id"] + ".json")
    return (
        header("WORKER", "Do EXACTLY ONE task, then exit.")
        + f"""
{task_block(t)}
Attempt {t["attempts"] + 1}. Verifier feedback from earlier attempt (fix this first): {t.get("feedback") or "none"}
Previous WAITING note (a job you launched earlier; check its PID/start time/log first): {t.get("wait_note") or "none"}
Dependency handoffs to read first (short):
{handoffs_for(st, t)}
Check Git and outputs/autopilot-state.json first so you never duplicate a commit, run, held-out use or job.
Self-check against EVERY acceptance criterion with real command output (logged to files). Do not claim what you did not run.
After each finished step follow AGENTS.md: update state + HANDOFF, run full unittest + Ruff before code commits, commit, push.
OUTPUT_FILE: {out}
WHEN DONE write that file:
{{"status":"DONE|WAITING|BLOCKED","summary":"...","evidence":["log paths / commands / commit"],
"recheck_after_s":1800,"followups":[{{"title":"...","detail":"...","acceptance_criteria":["..."],"priority":"P0-P3","why":"...","goal_link":"..."}}]}}
and a SHORT handoff {P("handoffs", t["id"] + ".md")} (<=40 lines: what changed, commit, job PID/log, how to verify, gotchas).
WAITING = a detached model job (yours, or another task's holding the single model slot) must finish before the
criteria can be checked; set recheck_after_s (300-7200) to the expected remaining time. You will be restarted later.
followups: max 3, only real bugs/gaps/splits/missing dependencies that serve the GOAL; each MUST carry
"goal_link":"<which GOAL.md criterion it serves>". No scope creep, no unrelated features, no duplicates.
BLOCKED only for things that truly need the user or are forbidden by SAFETY (record in HANDOFF "Viec nguoi dung lam sau").
{SAFETY}"""
    )


def verifier_prompt(st, t, res):
    out = P("verification", t["id"] + ".json")
    return (
        header(
            "VERIFIER",
            "Independently check ONE task. Do NOT trust the worker. Do NOT modify any file except your output.",
        )
        + f"""
{task_block(t)}
Worker claim (unverified): {json.dumps(res, ensure_ascii=False)[:2500]}
Worker handoff: {P("handoffs", t["id"] + ".md")}
Inspect the REAL state: git log/diff of the commits named, the files/metrics/journal lines claimed, the job logs.
Re-run cheap checks yourself (full unittest suite with LIFEMATE_DATA_ROOT, Ruff lint + format --check, any
script the criteria name). Never launch model jobs, never use dev-B/validation, never commit or push.
Also FAIL if any SAFETY rule was broken (held-out budgets, merge/force-push, unlisted model, leaked labels, secrets).
A measured negative experiment with complete evidence and a recorded discard decision is PASS for task completion;
a scientific gate FAIL is not itself a verification FAIL. Follow GOAL decisions on accepted historical logging issues;
do not block T009 ASR reuse or require a rerun for the historical transcript-printing issue.
Grade every acceptance criterion PASS/FAIL with the evidence you observed.
OUTPUT_FILE: {out}
Write that file:
{{"verdict":"PASS|FAIL|BLOCKED","criteria":[{{"criterion":"...","result":"PASS|FAIL","evidence":"..."}}],
"reasons":["short, specific, stable wording"],"corrective_tasks":[{{"title":"...","detail":"...","acceptance_criteria":["..."],"priority":"P0-P3","why":"...","goal_link":"..."}}]}}
PASS only if every criterion passes. BLOCKED only if it can never pass without the user. corrective_tasks: max 3,
only for separable prerequisite work (otherwise leave empty; the worker retries with your reasons).
{SAFETY}"""
    )


def planner_prompt(st):
    return (
        header("PLANNER", "Plan only. Do NOT write code, run models or commit.")
        + f"""
Split GOAL.md into small tasks (each finishable by one worker session of < 2 h; long model jobs run detached and
the worker reports WAITING), with depends_on (titles or ids) and concrete, checkable acceptance criteria.
Existing tasks (do not duplicate): {json.dumps([[t["id"], t["title"], t["status"]] for t in st.tasks], ensure_ascii=False)[:4000]}
OUTPUT_FILE: {P("plan-out.json")}
Write that file: {{"tasks":[{{"title":"...","detail":"...","acceptance_criteria":["..."],"depends_on":["..."],"priority":"P0-P3","why":"...","goal_link":"<GOAL.md criterion>"}}]}}
Max {MAX_BATCH} tasks, ordered by the GOAL deadlines. Nothing outside GOAL.md.
{SAFETY}"""
    )


def auditor_prompt(st):
    tasks = [
        [t["id"], t["title"], t["status"], (t.get("feedback") or "")[:120]]
        for t in st.tasks
    ]
    return (
        header(
            "AUDITOR",
            "Audit the REAL product against GOAL.md. Do NOT modify files except your output.",
        )
        + f"""
Tasks so far: {json.dumps(tasks, ensure_ascii=False)[:6000]}
For EVERY numbered completion criterion in GOAL.md check real evidence (git log on the branch, committed reports,
experiments.jsonl, state counters, tests + Ruff run by you). Respect deadlines: a criterion whose date has not
arrived and whose prerequisites are not met is a gap, not complete. Steps that only the user can do count as met
when fully prepared and listed in HANDOFF "Viec nguoi dung lam sau". Never launch model jobs or use held-out data.
OUTPUT_FILE: {P("audit-out.json")}
Write that file: {{"complete":true|false,"criteria":[{{"criterion":"...","status":"PASS|FAIL","evidence":"..."}}],
"gaps":[{{"title":"...","detail":"...","acceptance_criteria":["..."],"depends_on":[],"priority":"P0-P3","why":"...","goal_link":"..."}}],"summary":"..."}}
complete=true only if every criterion is PASS. Max {MAX_BATCH} gaps, each tied to a GOAL criterion; nothing new beyond GOAL.md.
{SAFETY}"""
    )


# ---------------------------------------------------------------- codex runner
def model_for(role):
    m = E(f"{role.upper()}_MODEL") or E("CODEX_MODEL") or ""
    return shlex.split(m)


def run_codex(st, role, prompt, tag, outfile):
    """Returns 'ok' | 'rate' | 'limit' | 'timeout' | 'error'. Child runs in its own session so
    Ctrl-C/SIGTERM to the orchestrator does not kill it (we stop after the step)."""
    if st.s["runs"] >= MAX_RUNS:
        return "limit"
    st.s["runs"] += 1
    n = st.s["runs"]
    base = P("logs", f"{n:04d}-{role}-{tag}")
    if outfile and os.path.exists(outfile):
        os.replace(
            outfile, outfile + f".prev{n}"
        )  # never read a stale file as fresh output
    st.save()
    argv = [
        CODEX,
        "exec",
        *FLAGS,
        *model_for(role),
        "-C",
        REPO,
        "-o",
        base + ".last.txt",
        "-",
    ]
    log(f"run {n} {role} {tag}")
    with open(base + ".log", "w") as lf:
        try:
            proc = subprocess.Popen(
                argv,
                stdin=subprocess.PIPE,
                stdout=lf,
                stderr=subprocess.STDOUT,
                cwd=REPO,
                start_new_session=True,
                text=True,
            )
        except OSError as e:
            log(f"cannot start {CODEX}: {e}")
            return "error"
        try:
            proc.stdin.write(prompt)
            proc.stdin.close()
        except BrokenPipeError:
            pass
        try:
            rc = proc.wait(timeout=RUN_TIMEOUT)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
            proc.wait()
            log(f"run {n} timeout after {RUN_TIMEOUT}s")
            return "timeout"
    try:
        tail = Path(base + ".log").read_text(errors="replace").splitlines()[-40:]
    except OSError:
        tail = []
    produced = bool(outfile) and jload(outfile) is not None
    if not produced and rc != 0 and RATE_RE.search("\n".join(tail)):
        st.s["transient_streak"] = st.s.get("transient_streak", 0) + 1
        return "rate"
    st.s["rate_sleep"] = 0
    st.s["transient_streak"] = 0
    return "ok" if rc == 0 or produced else "error"


def backoff(st):
    st.s["rate_sleep"] = min(RATE_MAX, max(RATE_BASE, st.s["rate_sleep"] * 2))
    st.save()
    log(
        f"rate limit / capacity error; sleeping {st.s['rate_sleep']}s (not counted as an attempt)"
    )
    nap(st.s["rate_sleep"])


# ---------------------------------------------------------------- task logic
def set_blocked(st, t, why):
    t["status"], t["blocked_reason"] = "blocked", why
    st.s["done_since_audit"] += 1  # a settled task is a change worth re-auditing
    log(f"{t['id']} -> BLOCKED: {why}")
    changed = True
    while changed:  # propagate to dependents
        changed = False
        for d in st.tasks:
            if d["status"] == "pending" and any(
                (st.get(x) or {}).get("status") == "blocked" for x in d["depends_on"]
            ):
                d["status"], d["blocked_reason"] = "blocked", "dependency blocked"
                log(f"{d['id']} -> BLOCKED (dependency)")
                changed = True


def ready(st):
    t_now = now()
    cands = [
        t
        for t in st.tasks
        if t["status"] == "pending"
        and t.get("not_before", 0) <= t_now
        and all((st.get(d) or {}).get("status") == "done" for d in t["depends_on"])
    ]
    cands.sort(key=lambda t: (PRIOS.index(t["priority"]), t["id"]))
    return cands[0] if cands else None


def valid_result(r):
    return isinstance(r, dict) and r.get("status") in ("DONE", "WAITING", "BLOCKED")


def valid_verdict(v):
    return isinstance(v, dict) and v.get("verdict") in ("PASS", "FAIL", "BLOCKED")


def fail(st, t, reasons, verdict=None):
    t["attempts"] += 1
    st.s["consec_fail"] += 1
    reasons = [str(r) for r in reasons][:6] or ["unspecified failure"]
    t["feedback"] = " | ".join(reasons)[:1500]
    sig = hashlib.sha1(norm(" ".join(sorted(reasons))).encode()).hexdigest()[:10]
    fp = fingerprint()
    t["sig_streak"] = t.get("sig_streak", 0) + 1 if sig == t.get("last_sig") else 1
    same_nochange = sig == t.get("last_sig") and fp == t.get("last_fp")
    t["last_sig"], t["last_fp"] = sig, fp
    log(
        f"{t['id']} -> FAIL {reasons[:3]} (attempt {t['attempts']}, streak {t['sig_streak']})"
    )
    if same_nochange:
        return set_blocked(st, t, "STUCK: same failure and repo unchanged")
    if t["sig_streak"] >= 3:
        return set_blocked(st, t, "STUCK: same failure signature 3x")
    if t["attempts"] >= HARD_ATTEMPTS:
        return set_blocked(st, t, f"STUCK: {HARD_ATTEMPTS} attempts")
    corr = st.add(
        (verdict or {}).get("corrective_tasks"),
        f"corrective:{t['id']}",
        True,
        MAX_CORRECTIVE,
        t["id"],
    )
    t["depends_on"] += corr
    t["status"] = "pending"


def do_task(st, t):
    t["status"] = "running"
    st.save()
    if not t.get("verify_only"):
        out = P("results", t["id"] + ".json")
        rc = run_codex(st, "worker", worker_prompt(st, t), t["id"], out)
        if rc in ("rate", "limit"):
            t["status"] = "pending"
            return backoff(st) if rc == "rate" else None
        res = jload(out)
        if not valid_result(res):
            return fail(st, t, [f"worker wrote no valid results file ({rc})"])
        t["handoff_prev"] = True
        if res["status"] == "WAITING":
            wait = max(
                WAIT_MIN, min(7200, int(res.get("recheck_after_s") or WAIT_DEFAULT))
            )
            t["waited_s"] = t.get("waited_s", 0) + wait
            t["wait_note"] = str(res.get("summary", ""))[:600]
            if t["waited_s"] > WAIT_MAX_HOURS * 3600:
                return set_blocked(
                    st, t, f"waited more than {WAIT_MAX_HOURS}h for a model job"
                )
            t["status"], t["not_before"] = "pending", now() + wait
            log(f"{t['id']} -> WAITING {wait}s: {t['wait_note'][:100]}")
            return
        if res["status"] == "BLOCKED":
            return set_blocked(st, t, "worker: " + str(res.get("summary", ""))[:300])
        t["result"] = res
    res = t.get("result", {})
    out = P("verification", t["id"] + ".json")
    rc = run_codex(st, "verifier", verifier_prompt(st, t, res), t["id"], out)
    if rc in ("rate", "limit"):
        t["status"], t["verify_only"] = "pending", True
        return backoff(st) if rc == "rate" else None
    t["verify_only"] = False
    v = jload(out)
    if not valid_verdict(v):
        return fail(st, t, [f"verifier wrote no valid verdict ({rc})"])
    if v["verdict"] == "BLOCKED":
        return set_blocked(
            st, t, "verifier: " + "; ".join(map(str, v.get("reasons", [])))[:300]
        )
    if v["verdict"] == "FAIL":
        return fail(st, t, v.get("reasons") or ["verifier FAIL without reasons"], v)
    t["status"], t["feedback"], t["finished"] = "done", "", stamp()
    st.s["consec_fail"] = 0
    st.s["done_since_audit"] += 1
    log(f"{t['id']} -> PASS")
    st.add(res.get("followups"), f"followup:{t['id']}", True, MAX_FOLLOWUPS, t["id"])


def ingest_inbox(st):
    path = P("inbox.md")
    if not os.path.exists(path):
        return
    lines = Path(path).read_text().splitlines()
    new, changed = [], False
    for i, l in enumerate(lines):
        m = re.match(r"^(\s*)- \[ \]\s+(.+)$", l)
        if m:
            text = m.group(2).strip()
            ids = st.add(
                [
                    {
                        "title": text,
                        "detail": "User request from inbox.md: " + text,
                        "acceptance_criteria": [
                            f"The user's request is done and evidenced: {text}"
                        ],
                        "priority": "P0",
                        "why": "user inbox",
                        "goal_link": "user inbox",
                    }
                ],
                "inbox",
                False,
                1,
                require_link=False,
            )
            lines[i] = f"{m.group(1)}- [>] {text}" + (
                f"  ({ids[0]})" if ids else "  (duplicate, skipped)"
            )
            changed = True
            new += ids
    if changed:
        write_atomic(path, "\n".join(lines) + "\n")
    if new and st.s["status"] in ("COMPLETED", "NEEDS_REVIEW"):
        st.s["status"] = "RUNNING"


def needs_review(st, why):
    st.s["status"], st.s["review_reason"] = "NEEDS_REVIEW", why
    blocked = [t for t in st.tasks if t["status"] == "blocked"]
    lines = [
        f"# NEEDS_REVIEW ({stamp()})",
        "",
        f"Reason: {why}",
        "",
        "## Blocked tasks",
    ]
    lines += [
        f"- {t['id']} {t['title']}: {t.get('blocked_reason')} | last feedback: {t.get('feedback', '')[:300]}"
        for t in blocked
    ] or ["- none"]
    lines += ["", "## Open tasks"] + [
        f"- {t['id']} [{t['status']}] {t['title']}"
        for t in st.tasks
        if t["status"] in ("pending", "running")
    ]
    lines += [
        "",
        "Next: fix/answer above, add lines '- [ ] ...' to inbox.md (or edit GOAL.md), rm STOP, run again.",
    ]
    write_atomic(P("review.md"), "\n".join(lines) + "\n")
    st.save()
    log(f"NEEDS_REVIEW: {why}")


def audit(st):
    out = P("audit-out.json")
    rc = run_codex(st, "auditor", auditor_prompt(st), f"A{st.s['audits'] + 1}", out)
    if rc in ("rate", "limit"):
        return backoff(st) if rc == "rate" else None
    a = jload(out)
    if not isinstance(a, dict) or not isinstance(a.get("complete"), bool):
        st.s["audit_fail"] = st.s.get("audit_fail", 0) + 1
        st.s["consec_fail"] += 1
        log(f"auditor wrote no valid audit-out.json ({rc})")
        if st.s["audit_fail"] >= 3:
            needs_review(st, "auditor failed 3 times")
        return
    st.s["audits"] += 1
    st.s["audit_fail"] = 0
    st.s["done_since_audit"] = 0
    blocked = [t["id"] for t in st.tasks if t["status"] == "blocked"]
    bad = [
        c
        for c in a.get("criteria", [])
        if isinstance(c, dict) and c.get("status") != "PASS"
    ]
    if a["complete"] and not bad:
        if blocked:
            return needs_review(
                st, f"auditor says complete but tasks are blocked: {blocked}"
            )
        st.s["status"] = "COMPLETED"
        write_atomic(
            P("final-audit.md"),
            f"# FINAL AUDIT ({stamp()})\n\n{a.get('summary', '')}\n\n"
            + "\n".join(
                f"- {c.get('criterion')}: {c.get('status')} ({c.get('evidence', '')})"
                for c in a.get("criteria", [])
            )
            + "\n",
        )
        log("COMPLETED (auditor verified every GOAL criterion)")
        return
    gaps = [g for g in a.get("gaps") or [] if isinstance(g, dict)]
    sig = sorted(norm(g.get("title", "")) for g in gaps)
    if sig and sig == st.s.get("last_gaps"):
        return needs_review(st, "auditor reported the same gaps again")
    st.s["last_gaps"] = sig
    added = st.add(gaps, f"auditor:A{st.s['audits']}", True, MAX_BATCH)
    if not added:
        return needs_review(
            st,
            "auditor: not complete and no new valid gap tasks"
            + (f"; blocked {blocked}" if blocked else ""),
        )


def plan(st):
    out = P("plan-out.json")
    rc = run_codex(st, "planner", planner_prompt(st), "P", out)
    if rc in ("rate", "limit"):
        return backoff(st) if rc == "rate" else None
    p = jload(out)
    if not isinstance(p, dict):
        st.s["consec_fail"] += 1
        log(f"planner wrote no valid plan-out.json ({rc})")
        return
    st.s["planned"] = True
    if not st.add(p.get("tasks"), "planner", True, MAX_BATCH):
        needs_review(st, "planner produced no valid tasks")


# ---------------------------------------------------------------- commands
def cmd_init(args):
    os.makedirs(HOME, exist_ok=True)
    for d in ("results", "handoffs", "verification", "logs"):
        os.makedirs(P(d), exist_ok=True)
    gitdir = git("rev-parse", "--git-dir")
    if gitdir:
        excl = os.path.join(REPO, gitdir, "info", "exclude")
        rel = os.path.relpath(HOME, REPO)
        if not rel.startswith(".."):
            os.makedirs(os.path.dirname(excl), exist_ok=True)
            cur = Path(excl).read_text() if os.path.exists(excl) else ""
            if f"/{rel}/" not in cur.split():
                with open(excl, "a") as f:
                    f.write(f"\n/{rel}/\n")
    here = os.path.dirname(os.path.abspath(__file__))
    goal = args.get("--goal") or os.path.join(here, "GOAL.md")
    if os.path.exists(goal) and os.path.abspath(goal) != P("GOAL.md"):
        write_atomic(P("GOAL.md"), Path(goal).read_text())
        log("copied GOAL.md")
    if not os.path.exists(P("inbox.md")):
        write_atomic(
            P("inbox.md"),
            "# Inbox: add lines like '- [ ] do X' (P0). The orchestrator marks them '- [>]'.\n",
        )
    st = Store()
    seed = args.get("--seed")
    if seed:
        if st.tasks:
            print("queue already has tasks; seed skipped (delete queue.json to reseed)")
        else:
            data = jload(seed)
            items = data["tasks"] if isinstance(data, dict) else data
            for it in items:  # one by one so title deps resolve in order
                st.add([it], "seed", False, 1, require_link=False)
            st.s["planned"] = True
            log(f"seeded {len(st.tasks)} tasks")
    st.save()


def cmd_status(_):
    st = Store()
    c = {}
    for t in st.tasks:
        c[t["status"]] = c.get(t["status"], 0) + 1
    lock = (
        Path(P("lock.pid")).read_text().strip()
        if os.path.exists(P("lock.pid"))
        else "-"
    )
    print(
        f"status={st.s['status']} runs={st.s['runs']} audits={st.s['audits']} consec_fail={st.s['consec_fail']} "
        f"lock_pid={lock} STOP={'yes' if os.path.exists(P('STOP')) else 'no'} {c}"
    )
    for t in st.tasks:
        extra = t.get("blocked_reason") or (
            f"wait until {datetime.fromtimestamp(t['not_before']):%m-%d %H:%M}"
            if t.get("not_before", 0) > now() and t["status"] == "pending"
            else ""
        )
        print(
            f"{t['id']} {t['status']:8} {t['priority']} a={t['attempts']} {'[auto] ' if t.get('auto') else ''}{t['title'][:70]} {extra}"
        )


def on_signal(signum, _):
    global STOPPING
    STOPPING = True
    log(f"signal {signum}: will stop after the current step")


def cmd_run(args):
    if not os.path.exists(P("queue.json")):
        cmd_init({})
    acquire_lock()
    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)
    caf = None
    if sys.platform == "darwin" and E("NO_CAFFEINATE") != "1":
        try:
            caf = subprocess.Popen(["caffeinate", "-dimsu", "-w", str(os.getpid())])
        except OSError:
            pass
    st = Store()
    for t in st.tasks:
        if t["status"] == "running":
            t["status"] = "pending"
            log(f"resume: {t['id']} running -> pending")
    st.s.setdefault("started_at", now())
    st.s["session_started"] = now()
    if st.s["status"] not in ("COMPLETED", "NEEDS_REVIEW"):
        st.s["status"] = "RUNNING"
    st.save()
    log(f"orchestrator start repo={REPO} home={HOME} flags={' '.join(FLAGS)}")
    code = 0
    try:
        while not stop_requested():
            st = Store()
            ingest_inbox(st)
            st.save()
            hours = (now() - st.s["session_started"]) / 3600
            limit = (
                f"MAX_RUNS {MAX_RUNS}"
                if st.s["runs"] >= MAX_RUNS
                else f"MAX_HOURS {MAX_HOURS}"
                if MAX_HOURS and hours >= MAX_HOURS
                else f"STOP_AT {STOP_AT}"
                if STOP_AT
                and datetime.now(timezone.utc) >= datetime.fromisoformat(STOP_AT)
                else f"{MAX_CONSEC_FAIL} consecutive failures"
                if st.s["consec_fail"] >= MAX_CONSEC_FAIL
                else f"{MAX_TRANSIENT} transient service errors in a row"
                if st.s.get("transient_streak", 0) >= MAX_TRANSIENT
                else ""
            )
            if limit:
                needs_review(st, "limit reached: " + limit)
                code = 2
                break
            if st.s["status"] == "RUNNING":
                t = ready(st)
                if t:
                    do_task(st, t)
                    st.save()
                    continue
                waiting = [
                    x["not_before"]
                    for x in st.tasks
                    if x["status"] == "pending" and x.get("not_before", 0) > now()
                ]
                if waiting:
                    nap(max(1, min(POLL, min(waiting) - now())))
                    continue
                if any(
                    x["status"] == "pending" for x in st.tasks
                ):  # unmet deps that are not blocked/done
                    stuck = [x for x in st.tasks if x["status"] == "pending"]
                    needs_review(
                        st, f"pending tasks can never start: {[x['id'] for x in stuck]}"
                    )
                    st.save()
                    continue
                if not st.s["planned"] and not st.tasks:
                    plan(st)
                elif st.s["done_since_audit"] or st.s["audits"] == 0:
                    audit(st)
                else:
                    needs_review(st, "queue drained, nothing new since last audit")
                st.save()
                continue
            if args.get("--exit-when-done"):
                code = 0 if st.s["status"] == "COMPLETED" else 2
                break
            nap(POLL)  # always-on: wait for inbox.md
    finally:
        log("orchestrator exit")
        release_lock()
        if caf:
            caf.terminate()
    return code


def main():
    argv = sys.argv[1:]
    cmd = argv[0] if argv else "status"
    args, i = {}, 1
    while i < len(argv):
        if argv[i] in ("--seed", "--goal"):
            args[argv[i]] = argv[i + 1]
            i += 2
        else:
            args[argv[i]] = True
            i += 1
    if cmd == "init":
        cmd_init(args)
    elif cmd == "run":
        sys.exit(cmd_run(args))
    elif cmd == "status":
        cmd_status(args)
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
