# LifeMate v27.9 lane B — interim summary

Status: INTERIM, as of 16 November 2026, 09:19 Asia/Ho_Chi_Minh. The first qualifying leader was proposed at07:57, its remote export passed the separate metadata checker at08:36, and five A recipients passed exact-manifest access checks at08:45. A has checked local tensors and materialized context; five qualification jobs still need terminal parity and image approval. This is not the18:00 model freeze or final image selection. Update this document at the freeze.

The last candidate must have a user-reported public score by 17:30; the model freezes at 18:00. Scores before 14:00 leave lane A more time to prepare an image. Lane B owns measurements, public accounting, candidate proposals and remote exports; lane A owns Docker, final image selection and parity.

## Current decision

The highest measured public score is retained G1d-c720 **58.33**, or +0.68 over the baseline G1d-first **57.65**. It exceeds the fixed **58.15** first-swap threshold. `outputs/handoff/v22/LB2A.json` was written at07:57:27 after the separate score checker succeeded. It proposes c720 to lane A; final image selection remains18:00. G1d-final58.14 was never rounded up or promoted.

A qualifying proposal also needs timeouts at50seconds <=1, T4 samples over27.5seconds <=70 and binding checkerGO. c720 passes with0/62 and its existing independent public bindingGO. This proposal does not establish image parity or shipping approval. G1d-first remains the earlier baseline; its S3 image is not shipping-approved.

Lane A's05:32 `A2LB.json` reports S3 full parity NO-GO: P50 580/634 identical, P30 58 unexpected differences, notebook316/317, timeout50=5/T4slow60. S2 is now an approved fallback with C4_GO=true and uploadable=true: P50 634/634, P30 zero unexplained differences, notebook317/317, timing0/48. Lane A has already handed its fallback tar link in its own chat. S2's retained exact-stack P50 reference score is55.62; this is not a new user score or a separate production30s score. User download, Drive upload and portal submission remain unconfirmed. Final model selection is still18:00, and the58.15 candidate threshold is unchanged.

B matched A's earlier parity/seal/CPU3 pins and now rehashed the three small C4, handoff-checker and chat-handoff receipts against A2LB: C4 SHA25691c798a45f6b7e4ac87d8f0b2d277b8414b0b11345573711c3bc3acb3fbc3b34, handoff checker986e756b4c7a3589c7f2f0ff524458a9f3764f58ad75e0ce5eab69f0a1249383, chat receipt1c19773d099b24899ddec067acb04bea6b9581a96ac9111e2f2903d13e56e644. Archive/image/release identities agree across these receipts. This is read-only acknowledgment of A's independent checks, not a B Docker/image/archive check. The CPU7200s smoke does not establish production30s or RTX5090 timing. No account loan or final-parity file is requested; A explicitly defers that file until after final model selection.

All public scores below are user reports matched to local file hashes and checked receipts. They are not an independent portal verification. Unspecified submission timestamps remain unspecified.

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

## Export and accounting handoff

The top two scored timing-eligible candidates are c72058.33 and G1d-final58.14, both exported. c720's existing plan was reused without modification; first push onacc21 succeeded07:58:44. Its terminal collection and separate producer/checker completed08:36:11,924,776,957 model bytes, private version1, release manifest3ac25655af76fe5e609c5e30da6f90e217547fba53a555575b3ec0986a2087ce. Export checker SHA2561edb5fe7bb8650461825e8835159789df27bcbab097dee9dd9909fed40aa0fbe was published immediately in LB2A. G1d-final and older c1440 exports have11,924,776,957 bytes each; older a/b soup has11,924,777,077 bytes. Preserve all four exports. No weights were downloaded to the Mac. Remote manifest/base/adapter checks do not grant local tensor-rehash, Docker-image or parity approval.

Budget header is `Sun left 0 / 12 | Mon left 17 / 20`. The screenshot and explicit submission order15->17->14 establish three Monday submissions/scores, debited once by the separate checked recorder. There are no pending handoffs. Preserve four user-choice/two final-parity reserves. File13 consumed no slot; requested repeat links did not consume slots. All12 Sunday scores remain unchanged.

Latest A2LB acknowledges c720 preparation and requests exact private export access foracc4/12/6/19/14. That request is fulfilled08:45: all5 read the exact checked release manifest. Initial GetKernel403 foracc12/14 was diagnosed; one scoped B-owner IAM mutation added only those2viewers, preserving privacy/version1/owner/all prior principals/group editor. A separate checker recomputed the raw IAM difference and all5manifest hashes; access receiptSHA256078f72b11084f89654e2b8e9f0d8c1de94b320c23242bf5e8c24f5748fbae121 is inLB2A. A must still verify mounted input access before launching. No account loan or final-parity handoff is requested; LANES has no transfers. Owned08:37 refresh:no active B claim,97.03GiB free;all8accounts heldforB5. No model download. S2 fallback remains C4GO/link handed by A. Every future launch still needs fresh exhaustive inventory/quota. At18:00 finalize LB2A,record all B-account loans until22:00 and update this summary. Hand final-image parity only on A's exact request; A's tar handoff is not a public prediction submission.

## Evidence and remaining steps

Score checks: `outputs/handoff/v22/C/v27C-v27lb-corrected-scores-2231.json`, `v27C-v27lb-last-two-scores-2327.json`, `v27C-v27lb-queued-scores-2338.json`, and `v27C-v27lb-monday-scores-0754.json`. The latest receipt binds the screenshot chronology and all three Monday debits; never replay its producer/checker.

Monday raw receipts: `C/v27C-v27lb-soup-g1d-first-c1440-public-01-delivery-v279-r01.json`, `C/v27C-v27lb-soup-g1d-first-g1g-first-public-01-delivery-v279-r01.json`, `C/v27C-v27lb-g1d-c720-public-01-delivery-v279-r01.json`, and the corresponding `a152-v279-r01.json` receipts for those pairs, c720 and c1080. `C/` here means `outputs/handoff/v22/C/`.

Failure/handoff receipts: `C/v27C-v27lb-g1g-final-terminal-diagnosis.json`, `C/v27C-v27lb-monday-pilot-first-pair-handoff.json` and `C/v27C-v27lb-monday-retained-c720-handoff.json`. Export receipts: `C/v27C-v27lb-{g1d-final,g1d-c1440,soup-g1a-g1b}-merge-01-export-metadata.json`.

The c1080 raw receipt is `C/v27C-v27lb-g1d-c1080-public-01-delivery-v279-r01.json`; its separate final handoff receipt is `C/v27C-v27lb-monday-retained-c1080-handoff.json`, both GO. Next: record incoming user scores once and handle A requests. Immediately write any qualifying leader to LB2A and start its export within30minutes. The B-local `retained_export.py` adapter binds the actual v279 receipt and evidence view for c720/c1080;8 refusal tests,compile,Ruff and both retained-source/view smokes passed at03:09. The original prepare/check/collect helpers remain unchanged.

At05:21, local export preparation and separate plan checking completed once for c720(acc21) and c1080(prospectiveacc1). Their plan receipts are GO with474source files rehashed each, source roundtripPASS and notebook compilePASS. The c720 plan was reused for its07:58 launch; c1080 remains an unlaunched reserve. Preserve both hash-pinned preflights, including their historical null public scores. Actual c720 launch and terminal metadata receipts are now GO. Do not repeat completed launch, terminal collection, producer or checker stages. No local weight download or A-owned write occurred.

The first candidate proposal was published07:57 and its export submitted07:58, within30minutes of the report. A acknowledged intake/source/training ancestry08:18 and complete dossier/parity-plan/five actual launches09:02; B matched those seven new receipt pins. A2LB09:17 now reports local tensors and materialized contextGO; B rehashed six additional small preparation/scored-reference/local-weight/context receipts and all match. The complete dossier/context includes the checked source/provenance; full parity, seal/build and image checks remain A-owned and unapproved. A explicitly marks the B access requestSATISFIED, with no further B access work. No active B remote job remains, no new public score or debit, and final selection remains18:00.
