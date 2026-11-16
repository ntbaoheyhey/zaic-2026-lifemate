# LifeMate resources

Current state, 2026-11-09: the user retired the old Docker pipeline; it is not the official submission pipeline. All three remaining LifeMate images and the old pipeline-03 tar were removed. Current BEST is recorded in research/lifemate/BEST.json; source package outputs/handoff/v17/c19-release and canonical model weights remain. W1-a050 leads on public and awaits its A152 guard. The unbuilt Solution 2 skeleton remains in outputs/release/v18-solution2-skeleton. Cleanup evidence and recovery: outputs/handoff/cleanup-2026-11-09-deep.md.

## Historical resources below are not current submission instructions

- Historical BEST release: outputs/release/pipeline-03/; exact retained Kaggle MMR package.
- Docker image: lifemate:pipeline-03-main-mmr; linux/amd64.
- Image ID: sha256:ee8f9579f2e2833acc0f3cdc527e6ff5f69903176a081df234630e0f5e630730.
- Package SHA-256: fc8032bb493da4d6537b9360c53db8b82d0a644ed2d18223b5b4b72769bdd85f; all68 measured files verified.
- Build/CPU2 structural smoke and772 postcleanup tests PASS. Verification: outputs/release/pipeline-03/verification.json.
- GPU Docker execution and A30 latency unmeasured; final_candidate=false. Frozen auto dtype only measured FP16 onT4.
- Pipeline03 public634: COMPLETE, make_submission/validate PASS. File outputs/submissions/pipeline-03-mmr-01/submission.jsonl; 634 rows,83 empty calls,4 timeouts. SHA256 3e0196b655efa45d90429da359eba252761b72ea3af37d46e85a040932527646. User-reported screenshot public29.68 at21:02:41, +3.24 vsE526.44; associated by conversation, portal bytes not independently verified. Evidence outputs/v11-p/public-mmr-user-score-01.json; no public tuning.
- E5 fallback: outputs/release/pipeline-02/, image lifemate:pipeline-02-main-e5; public26.44.
- No local release tar remains. Pipeline02 tar (13731727360 bytes) retired after complete private remote backup; Docker02 and Docker03 image IDs rechecked unchanged.
- Tar SHA-256: 222c1a7808741ee3c8b44aaf3c0293c33e8aa550235c5fef8fd87acfa3088a64.
- Backup COMPLETE: private MyDrive/ZAIC2026-LifeMate-backup, chunkfolderID1s485zMQ424ybd-H-ZcuSlai2c54AqNZ_; all137parts and manifest downloaded/readback SHA verified. Manifest DriveID1kIXFWKPXnKdej1qOKAjCIgQOByOeMLO9; local outputs/backup/pipeline02-drive-chunks-02/pipeline-02-main-e5.tar.manifest.json. Verify ordered part sizes/SHA, concatenate raw bytes, verify full tar SHA before docker load. Receipt outputs/v11-p/backup02-completion-01.json; tombstone outputs/release/pipeline-02/pipeline-02-main-e5.tar.DELETED.json.
- Pipeline01 duplicate weights/image retired; metadata and restoration tombstones preserved. Its prior Drive confirmation: outputs/release/pipeline-01/drive.json.
- Notebook provenance: notebooks/pipeline-03/provenance.json. Prior validated public634: outputs/submissions/sub-main-e5-01/submission.jsonl.
- User handles competition portal submission. Private ZAIC Kaggle notebooks/datasets are automatically shared through SDK IAM with Zalo AI Challenge 2026, Editor for both, followed by readback verification; see `kaggle/ZAIC-SHARING.md`. Backup remains private.
