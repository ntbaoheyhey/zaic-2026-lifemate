# Proposed storage exception for c720

Status: PREPARED FOR USER DECISION; no deletion authorized or executed.

The current authority, codex-v27-single.md section1, says: "Never delete sealed
archives, DONE files, collected outputs of scored files, or S1." An explicit
user override is required for the two archives below. SectionT model selection
and all qualification gates remain unchanged.

The current safe Docker free-block trim was executed once and independently
checked: work/v27/c720-docker-reclaim-v279/result-check.json. It recovered no
material capacity. Free space was97.04GiB. Existing unprotected Docker images
have little unique storage; historical S1 context weights share protected inodes.

Proposed exception, limited to these two obsolete failed-portal archives:

| Archive | Exact bytes | Failure |
|---|---:|---|
| outputs/release/v24-solution1-c21-013/zac2026_lifemate_v24_s1.tar.gz | 15754351656 | Portal rejected the /code layout |
| outputs/release/v27-s1b/zac2026_lifemate_v27_s1b.tar.gz | 15754351961 | Portal found no regular /result/submission.jsonl |

Together:31,508,703,617 bytes, approximately29.34GiB logical capacity. Actual
host free space must be measured after deletion; this is not a guarantee of
physical reclamation or build admission.

Retain every Docker image, all source/model files, every qualification and
failure receipt, hashes, DONE records, and the checked S2 fallback tar. No B
files, data, active jobs, current c720 material or other user files are included.

If the user approves, first hash the actual two archives and match their retained
archive/C4 receipts; check idle locks and unchanged paths; record tombstones with
image IDs and reconstruction instructions; perform a separate bounded review;
then remove only these two paths and independently verify preserved state and
actual reclaimed space. The original archive bytes would be gone; a new archive
can be exported from the retained image but its gzip checksum is not promised
to match the original.

At the observed97.04GiB, this could raise free space to roughly126.38GiB. Planning
estimates are8.23GiB for the new LLM, about21.25GiB for image storage and14.67GiB
for the final tar. ASR must be hash-verified and reused via a native clone; no
unverified duplication or hardlink mutation. Actual95GiB build/export/import
admission and80GiB throughout still apply; estimates cannot replace checks.

Alternative: the user frees at least35GiB of unrelated storage independently.
All c720 work independent of local storage continues while the decision is pending.
