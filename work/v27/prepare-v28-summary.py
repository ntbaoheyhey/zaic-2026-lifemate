"""Prepare a final-summary skeleton without asserting unmeasured approval."""
from pathlib import Path
root=Path(__file__).resolve().parents[2]
p=root/'research/lifemate/v28-final-summary.md'
assert not p.exists()
history=(root/'research/lifemate/v27-B-summary.md').read_text()
start=history.index('## Sunday files')
end=history.index('## Export and accounting handoff')
text='''# LifeMate v28 — final-summary draft

Status: DRAFT11:43VN16November2026. c720 is the selected shipping route; no final c720 image/archive approval yet. Fill archive and qualification fields only after C4 GO.

## Planned final

G1d retained c720, alpha1, F5 initializer; W-PL all5036epoch4; controller453ae9f1 recovery+date cap3; qualified source f616445c. Exact-stack user-reported public score58.33. MD5/SHA256/archive bytes/path: PENDING.

S2 remains the checked fallback: public55.62, MD5 374c4b8ef4fe2916f11e34e97844b8cc,15,755,159,447bytes. It was handed in the earlier chat around05:30; user upload/test result remains unknown.

## Why S3 failed

S3 P50 matched580/634. Of54 differences,53 were model_unavailable after four hard timeouts exhausted the initial worker plus three restarts; one was a hard-timeout call prefix. P30 had58 unexplained comparisons:53 inherited the failed P50 baseline and5 were independent deadline prefixes. Notebook matched316/317, with a hard-cutoff call-count mismatch. This did not establish a model-quality failure; it failed the runtime/parity shipping gates. No S3 image was approved.

## Restart-cap finding

W2 independently checked all6 retained S2/S3 P30 runs,1902 executions:0hard kills,0worker restarts,0model_unavailable. Repeated panels are not1902unique examples. Maximum observed elapsed27.360979416seconds. Source uses soft admission27seconds and work cutoff28.5seconds; the reporting threshold is27.5seconds. Cap exhaustion remains theoretically possible after4worker losses. c720 P30 supplement: PENDING. Source unchanged.

## c720 qualification and archive

Five primary jobs are terminal at11:43, collection/checks underway. Three rescues were preregistered10:09 but were not pushed before the fixed11:30 cutoff during the user-requested pause10:13–11:42, so they are skipped. No output-based attempt selection occurred.

P50/P30/notebook, timing, K1–K5/K5b, CPU3, K3 twice on identical MD5, C4: PENDING.

## What was not measured

No RTX5090 execution/latency, no private score and no separate production30-second public score. CPU emulation smoke only establishes functionality under its extended diagnostic watchdog. T4 timings do not establish RTX5090 latency.

## Retained public measurements

The following historical measurements are reused from v27-B-summary.md without new submissions, scores or budget debits. Sunday0/12 and Monday17/20 remain available as recorded.

'''
p.write_text(text+history[start:end]+'\n## Portal result\n\nNot yet reported by the user.\n')
print('Prepared draft summary; no shipping approval asserted.')
