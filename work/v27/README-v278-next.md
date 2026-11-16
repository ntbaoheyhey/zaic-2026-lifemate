# v27.8 finishing operations

Superseded operational handoff: read `work/v27/README-v279-A-next.md` first.
The v27.9 top box owns lanes, candidate selection and every current deadline.

Source commit: `f616445c4b17ac671406813d2f2d62c985e3b3f4` in the ship worktree.
Use the repository `.venv/bin/python`. Compile any operation script before running it.
No final image or archive is approved yet. Never repeat a launch with a saved push receipt.

## Qualification

S3: all five `v27b-s3-*-02` launches completed. S2-pre: all five
`v27b-s2pre-*-01` launches completed; the serialized launcher ended21:43.
Use the job lists in each `qualification-preparation-v278/receipt.json`.

1. At terminal, run `work/v27/collect-qualification-v278.py JOB`.
2. Separately run `work/v27/checker/qualification-v278.py JOB`.
3. When all five finish, run `work/v27/aggregate-qualification-v278.py S3`,
   then separately the same command with `--checker`. Use `S2` for the fallback.

Collectors/aggregate terminal paths are compiled but still await their first real
terminal inputs. Preserve any failed attempt and diagnose it before retrying.
The existing parity/seal contract requires634/634; the user's allowance for up to
three explained differences must be addressed only if the actual evidence needs it.

## Primary image

1. Run `work/v27/seal-s3-v278.py` for a read-only readiness check. It currently
   reports missing complete GPU parity and makes no changes.
2. After both raw parity results are GO and the timing gate passes, run it with
   `--execute`. Then run `work/v27/checker/s3-seal-v278.py` separately.
3. Run `work/v27/build-s3-final-v278.py`. It requires the separate sealed-context
   GO,95GiB free and the unchanged CUDA runtime base. It writes K1 in
   `outputs/release/v27-s3/final-build-v278/`.
4. Run `work/v27/run-k5-final-v278.py`; then independently rerun with `--checker`.
   These require an actual sealed production `.run.json` and all three real train
   ToolEnv hashes. Preseal fallback tests cannot substitute for them.
5. Complete real offline CPU3/K4 using the existing S1b smoke/temporary VM-sizing
   procedure adapted to S3. Restore VM settings afterward. Keep one Mac model.
6. K2, export/gzip/hash, K3 on the exact archive, separate K3/tar inspection and
   imported-image binding/C4 remain mandatory. Bind K5/K5b image IDs to the final
   archive MD5 in SUBMIT.md. Only then mark upload approval; VK2 DONE also requires
   the final-image K5 and K5b checker result.

The preparation scripts have syntax checks and a missing-parity negative check;
their successful seal/build/K5 paths remain unexercised. No production result is
inferred from preparing them.

## Current operations

- Soup(a,c) public02 is collected and independently checked: all634 valid;
  A15292.68806485911749 versus87.19098883572569; final-state identity92.90220820189275%
  to a scored file. §P delivery NO-GO; no public slot used.
- G1e02 ERROR is collected. The actual exception is an expired model setup
  deadline, before training; missing failed-source attachment remains an
  independent binding failure. Use `v27C-g1e02-diagnosis-v278-r02.json`; the earlier
  diagnosis has an incorrect approximate start timestamp and is retained.
  Remaining original14h budget3991.126965776006s; no untested recovery retry.
- Complete20-account claim/quota snapshot ended21:50:05. A deeper idle-account
  inventory confirmed acc17 empty but hit HTTP429 on acc1. Do not immediately
  repeat the exhaustive scan. The installed official Kaggle API documents
  honoring Retry-After and backing off. Preserve the partial log; queued/running
  jobs were not changed.
- B22's NOT-FOR-SUBMISSION archive was already removed18:29 under V7, recorded in
  `work/v27/b22-rehearsal-tar-reclamation.json`. Its image was removed21:38.
  Do not count those bytes again. Source contexts and canonical weights remain;
  S1/S1b archives remain protected.

Use `refresh-now-live-v278.py`, not the superseded hardcoded refreshers. Update its
milestone text after an actual seal/build. Keep the single current-chat heartbeat
ACTIVE. Controller/BEST/final_llm/public budget are unchanged.
