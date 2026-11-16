# Selected final LifeMate archive

Model selected at 2026-11-16T20:16:29.451955+07:00: c720. Exact public score 58.33000.
User-directed selection after all fifteen remaining submission jobs ended and were independently raw-reviewed; candidates failing existing full-parity requirements were excluded.
F5-initialized G1d trajectory, alpha1; W-PL all5036 epoch4; controller453ae9f1 recovery+date cap3, untranslated fallback disabled.
Frozen inference source: f616445c4b17ac671406813d2f2d62c985e3b3f4.

Archive: `outputs/release/v27-g1d-c720/final-build-v279/zac2026_lifemate_v27_c720.tar.gz`
Bytes: 15758030348
MD5: `0e4c5ece0a4a1bda6d18b906c4d00ebb`
SHA256: `9b343b8ed9535d9c2958a4c63c0d2743e813b19b41f4d363a09a7cb63cdfe8af`
Image: `sha256:232f78b32cbbe364b2dd2dd85988780508d54bdc23c264af80f602209b528b1e`

Upload this archive to Drive with Anyone with the link access; submit that link and the MD5 on the portal.
Use today's sole Docker solution test for this selected final image. The user performs upload/submission.
Portal deadline:16November2026at23:59VN. Upload/test/result remain unreported.

Public file: `outputs/public/v28-final/18-c720-final-parity.jsonl`, SHA256 `1a0aa8af8ec6819fce663a5ccc0ad3e981d84a32008ed7702435ba0b71b44552`.
P50: 632/634 exact plus2 verified hard-timeout prefixes.
P30: 575 exact plus59 verified deadline prefixes;0 unexplained.
Notebook:317/317. Timeouts@50:4; T4 samples>27.5seconds:66.
Explicit user approval for c7204timeouts/66slow; numeric timing gate failed.
K1–K5/K5b, real CPU3, two K3 checks of the same MD5 and independent C4:PASS.

No RTX5090 execution/latency, private score or separate production30-second public score was measured.
CPU emulation smoke establishes functionality under its extended diagnostic watchdog, not30-second speed.
The runtime permits three worker restarts. W2 observed0hard kills/0restarts in8P30runs/2536executions across S2/S3/c720, with repeated panels.
This is observed evidence, not a guarantee against future worker failure.

## W4b model selection

| Candidate | Exact public score | Timing @50 / T4>27.5s | Swap status |
|---|---:|---|---|
| s81 | 58.18000 | 3 / 63 | does not meet public score/timing/cutoff bar |
| s82 | 59.02000 | 0 / 60 | full-parity NO-GO |
| s83 | 58.36000 | 3 / 59 | does not meet public score/timing/cutoff bar |

Sun left 0 / 12 | Mon left 13 / 20

## Historical measurements through13:57 (dated appendix)

## Why S3 failed

S3 P50 matched580/634. Of54 differences,53 were model_unavailable after four hard timeouts exhausted the initial worker plus three restarts; one was a hard-timeout call prefix. P30 had58 unexplained comparisons:53 inherited the failed P50 baseline and5 were independent deadline prefixes. Notebook matched316/317, with a hard-cutoff call-count mismatch. This did not establish a model-quality failure; it failed the runtime/parity shipping gates. No S3 image was approved.

## Restart-cap finding

W2 independently checked all6 retained S2/S3 P30 runs,1902 executions:0hard kills,0worker restarts,0model_unavailable. Repeated panels are not1902unique examples. Maximum observed elapsed27.360979416seconds. Source uses soft admission27seconds and work cutoff28.5seconds; the reporting threshold is27.5seconds. Cap exhaustion remains theoretically possible after4worker losses. c720 P30:634executions,0hard kills/0restarts/0model_unavailable, independently checked. Total8P30runs/2536executions all0hard kills/restarts. Source unchanged.

## c720 qualification and archive

Five primary jobs completed and were collected/raw checked by11:45. Three rescues were preregistered10:09 but were not pushed before the fixed11:30 cutoff during the user-requested pause10:13–11:42, so they are skipped. No output-based attempt selection occurred.

V28parityGO:632/634exact+2verified hard-timeout prefixes; P30zero unexplained,59verified deadline prefixes; notebook317/317. All61prefix states were reexecuted through ToolEnv. Timing4timeouts@50/66T4slow: explicit user approval to continue c720. Old stricter-v279NO-GO receipts preserved. K1–K5/K5b,CPU3,K3twice all PASS; actual archive C4 GO. See the exact archive fields and linked SUBMIT above.

## What was not measured

No RTX5090 execution/latency, no private score and no separate production30-second public score. CPU emulation smoke only establishes functionality under its extended diagnostic watchdog. T4 timings do not establish RTX5090 latency.

## Retained public measurements

The following historical measurements are reused from v27-B-summary.md without new submissions, scores or budget debits. The historical pre-file18 balance was Sunday0/12 and Monday17/20. Current balance after the single file18 debit: Sunday0/12; Monday16/20 remaining.

## Sunday files — all twelve scored

Files01–08 are under `outputs/public/v27.9-nop-ngay/`;09–12 are under `outputs/public/v27.9-nop-tiep/`. Full hashes, exact jobs and receipts remain in `outputs/handoff/v22/PUBLIC.md`, `PUBLIC-BUDGET.md` and the per-job `.score.json` records under `outputs/public/`.

| File | Init line | Public | Timeout50 | T4 slow | Timing eligible |
|---|---|---:|---:|---:|---|
| 01-g1d-final.jsonl | F5 | 58.14 | 0 | 64 | yes |
| 02-g1d-c1440.jsonl | F5 | 57.72 | 1 | 64 | yes |
| 03-soup-g1a-g1b.jsonl | F4 | 55.67 | 0 | 60 | yes |
| 04-soup-g1a-g1c.jsonl | F4 | 56.68 | 1 | 60 | yes |
| 05-g1c-final.jsonl | F4 | 56.01 | 0 | 59 | yes |
| 06-g1a-final.jsonl | F4 | 55.83 | 3 | 66 | no |
| 07-g1b-final.jsonl | F4 | 55.52 | 0 | 62 | yes |
| 08-g1f-final.jsonl | F4 | 56.65 | 2 | 69 | no |
| 09-g1g-first.jsonl | F5 | 57.29 | 2 | 59 | no |
| 10-soup-g1d-first-final.jsonl | F5 | 57.95 | 3 | 64 | no |
| 11-f5-recovery-date.jsonl | F5 | 55.69 | 0 | 63 | yes |
| 12-g1c-first.jsonl | F4 | 55.93 | 0 | 49 | yes |

The corrected chronological submission sequence for the screenshot was06→04→05→08→07. That correction supersedes the earlier mistaken order. Files01/02/03/09/10 had already reserved slots, so their later scores did not incur a second debit.

## Monday measurements and unmeasured candidates

| Planned file | Candidate | Matched A152 | Delta vs same F5 parent | Public status |
|---|---|---:|---:|---|
| 13 | uniform G1d-first/c1440 soup | 91.15829346092504 | 1.903195488721778 | Raw GO634/634; delivery NO-GO, not handed |
| 14 | uniform G1d-first/G1g-first soup | 91.9736842105263 | 2.7185862383230415 | User submitted07:54:50; public57.53; charged once |
| 15 | retained G1d c720 | 92.5219298245614 | 3.2668318523581377 | User submitted07:54:15; public58.33; qualifying leader proposed07:57 |
| 16 | G1g-final | not measured | not measured | Final source NO-GO; no final public/A152 launch |
| 17 | retained G1d c1080 | 92.8030303030303 | 3.547932330827038 | User submitted07:54:33; public57.89; charged once |
| 18 | final-image c720 P50 parity | same c720 checkpoint | same c720 checkpoint | User-reported58.33000; charged once; submission timestamp unspecified |

The matched F5 parent A152 is89.25509797220326. Each reported A152 result has a separate checker that reexecuted child and parent raw traces. These are development-panel results, not public-score estimates.

File13's raw output has623/634 final states identical to scored file10 (57.95), or98.26498422712933percent. The current98percent delivery gate therefore holds it. Its intended delivery path was never created. Timeout50=2/T4slow64 also fails the separate model-swap timing rule; timing is not the cause of the public hold.

File14 has raw/delivery GO634/634, maximum scored state identity93.37539432176656percent, timeout50=3/T4slow64. It is allowed as a public measurement but cannot qualify for a model swap with those timing counts. Its exact file is `outputs/public/v27.9-mon/14-soup-g1d-first-g1g-first.jsonl`, SHA256 `7fa2aa3560f1164c177efb9f5087a0ac76ada75e84e7733916995ffd287edc92`.

File15 has raw/delivery GO634/634, maximum scored state identity93.53312302839117percent at handoff, timeout50=0/T4slow62 and public58.33. Its exact file is `outputs/public/v27.9-mon/15-g1d-c720.jsonl`, SHA256 `599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a`. Separate preview/check/deliver/verify stages completed at03:21, followed by the03:22 notification and a user-requested link re-share at07:49. Submission/score arrived at07:54; no completed handoff stage was replayed.

File17 has raw/delivery GO634/634, maximum scored state identity95.42586750788644percent at handoff, timeout50=0/T4slow61 and public57.89. It passes timing but falls below58.15. Its exact file is `outputs/public/v27.9-mon/17-g1d-c1080.jsonl`, SHA256 `f600d4c50624aa6101ca316add1181ee401e1ded665a378ca8e62fa804b9d1c5`. Separate checker and all four Monday handoff stages completed by04:50. All B public/A152 measurements are terminal, collected, checked and scored when handed; completed stages must not be replayed.

G1g-final stopped at2072/2600 sources, epoch0,518 updates,0 skipped steps and finite arithmetic. The complete logs identify the segment time cap and explicit incomplete-final rejection. Its independently checked final verdict is NO-GO. No training retry, use of the partial checkpoint as a final, final public/A152 launch or final soup was performed. Both the02:30 final-inference launch milestone and the07:00 G1g-final public-handoff milestone were missed for this reason. The07:00 exception was recorded at07:03 using the existing independent diagnosis; no completed technical check was rerun. B4 files14/15/17 were checked and handed before07:00, while13 remains held for identity. The17:30/18:00 deadlines remain unchanged.

## What the measurements support

The F5-initialized line leads this measured set: G1d-c72058.33 versus the highest measured F4-initialized result56.68. This is an observed comparison among these runs, not a controlled causal estimate of initialization alone or a prediction of private ranking.

Checkpoint choice matters within G1d: first57.65, c72058.33, c108057.89, c144057.72 and final58.14. c720 is the measured leader; its advantage is not monotonic with checkpoint age or A152 ranking. The same-flags F5 parent scores55.69,1.96 below G1d-first; this is evidence for the measured trajectory under the fixed inference stack, without a statistical-significance claim.

Soup gains are pair-dependent. The a/c soup56.68 exceeds both final parents55.83/56.01, while the a/b soup55.67 does not beat the stronger parent55.83. The F5 first/final soup57.95 falls below its stronger parent58.14. File14's first/first soup57.53 is below its G1d-first parent57.65 although above G1g-first57.29. No scored F5 uniform soup beats both parents, so the weighted F5 soup gate remains closed.

A152 improvements do not determine public ranking: the a/b soup has A152 delta+5.533625730994132 but public55.67, while G1d-final has A152 delta+3.3545511506037684 and public58.14. The parents differ across these lines, so these deltas must not be treated as a matched causal comparison. Prior B1 learning also establishes that state identity alone cannot recover paired tool-call score variance. The+0.5 swap margin is an operational rule, not a significance test. No public predictions or scores were used as training data or for per-ID tuning.


## Portal result

Not yet reported by the user.

## [V28] File18 user score 2026-11-16T12:17:30.342803+07:00

User reported58.33000 for outputs/public/v28-final/18-c720-final-parity.jsonl, SHA256 1a0aa8af8ec6819fce663a5ccc0ad3e981d84a32008ed7702435ba0b71b44552. This exact final-image P50 parity file now has public58.33, equal to the earlier c720 reference. Submission timestamp unspecified. Monday17→16 charged once; Sunday0 unchanged. Production30-second output and private score remain unmeasured.
