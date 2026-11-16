superseded by codex-v20.md (v20.4)
# v20.2 follow-up: do not stop until the work is done

This is an addition to v20 and v20.1. The plan, gates, calendar, GPU budget and safety rules do not change. Apply it now, add one line to V20-NOW ("v20.2 no-stop rules active"), commit, and continue your current step.

## The rule

**You are not done until the §4 calendar is finished: the 14/11 12:00 freeze, then the Solution #2 package.** Until then, every turn ends with work, not with a report.

1. **A report is not the end of a turn.** After any message to the user (gate verdict, public file, BEST change, blocker), immediately take the next item from §6 in the same turn.
2. **Never end a turn while anything is runnable.** Before ending a turn, write in V20-NOW:
   - "Nothing runnable because: …", naming each §6 item and why it is blocked;
   - the time of the next job check.

   If you cannot fill in a concrete reason for every item, you are not allowed to end the turn.
3. **Waiting for Kaggle is not a reason to stop.** While jobs run, do §6 work: G0-BUG checklist, the G2-a generator, the Track A ASR screen, manifests, eval assembly, and decision-changing research. If truly nothing is runnable, `sleep` for at most 8 minutes, check the jobs, and continue. Never end a turn just to wait.
4. **Do not ask the user for permission for things v20 already authorises.** That covers:
   - launches within the 4-job cap and the pre-registered gates;
   - synthetic tasks up to 10,000;
   - G0/G1/G2/G3 runs that passed their gate;
   - ASR screening;
   - public file preparation.

   Decide, record it in BOARD, and act. Ask the user only for what is outside v20: spending, portal submission, sharing, rule questions, or anything not covered by a gate.
5. **Fix it yourself first.** On an error (failed push, OOM, missing input, syntax error, stale hash, timeout):
   - diagnose it, fix it, and retry once with the fix, within the same GPU cap;
   - record one line in V20-FINDINGS;
   - escalate to the user only if the second attempt fails **and** the fix needs a decision v20 does not give you.

   An error is never a reason to stop the whole session. Switch to another runnable item.
6. **The schedule is a safety net, not a pace.** The 15-minute schedule only restarts you if a turn ended. It does not mean "work 1 minute, then wait 14".
7. **A finished job gets collected and evaluated within 30 minutes of finishing.** Never leave a completed run unread.
8. **Self-check every 2 hours** (V20-NOW line): "On track with §4? Runnable items left? What did I finish since the last check?" If nothing was finished in 2 hours, pick the highest-value runnable item and do only that until it produces a file.

## Allowed stops (the only ones)

- The user explicitly says stop or pause in the chat.
- A safety rule from v20 §8 blocks every remaining item, written in V20-NOW.
- Everything in §4 is done, including the Solution #2 package checklist after 14/11 12:00.

In any other case, continue.
