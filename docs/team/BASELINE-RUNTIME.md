# Retained baseline runtime — v13 preparation

**Main200 + MMR + ASR2 remains BEST. v13 is NOT LOCKED.** This T020 handoff exports metadata from existing receipts. It performs no installation, inference, ToolEnv replay, training, upload or A30 measurement. Read [baseline-runtime.json](baseline-runtime.json), [workstreams](WORKSTREAMS.md) and [CPU setup](ENVIRONMENTS.md).

## Measured identity

| Component | Retained identity and evidence |
|---|---|
| LLM | Qwen3.5-4B fine-tuned checkpoint 200; merged tensor count 4,539,265,536. The manifest records the base revision, export hash, all model-file hashes and merged weight SHA256. |
| ASR | Qwen3-ASR-0.6B fine-tuned checkpoint 792; 782,426,112 tensors; deterministic Vietnamese, 256 tokens, no auxiliary context/postprocessing. |
| Retrieval | MMR quota, lambda 0.7, at most one empty demonstration; BM25 k1=1.2/b=0.75, request weight 2, two history user turns. Exact bank and selector hashes are in the manifest. |
| Controller | Native protocol; 10 steps, 256 generation tokens, context 16,384, repeated-call blocking, 2,048 demonstration tokens, minimum generation reserve 3 seconds and hard watchdog 30 seconds. All other policy flags are exported explicitly. |
| Runtime | Measured Kaggle T4×2: Python 3.13.16, torch 2.11.0+cu130, CUDA 13.0, Transformers 5.13.0, tokenizers 0.22.2, accelerate 1.12.0, NumPy 2.1.3. Additional package pins and source hashes are in the manifest. |
| Package | Sealed manifest SHA256 `fc8032bb493da4d6537b9360c53db8b82d0a644ed2d18223b5b4b72769bdd85f`; 68 file hashes. Phase0 rehashed all 68; T020 reuses that receipt and checks metadata consistency. |

The retained package requests **auto dtype** and was observed in FP16 on T4. It may choose BF16 on A30. Do not silently replace that policy with a fixed dtype or claim A30 parity. Docker's structural check did not load a model or write predictions; GPU container execution and A30 latency are unverified.

Some frozen package headers still say E5 or pretrained. These are inherited labels. The nested merged-checkpoint metadata, actual weight hashes, MMR run fingerprint and current BEST identify the measured configuration. The manifest records the discrepancy explicitly; old package bytes remain unchanged. The current repository has newer rendering/infrastructure code and is not byte-identical to the measured source.

## Reproduction prerequisites

1. Obtain authorized competition inputs, runtime and the exact private artifacts from their owners. The manifest lists the two private public-generation datasets and ASR/main model-output notebooks. The tracked [part0 metadata](../../notebooks/pipeline-03/part0/kernel-metadata.json) and [part1 metadata](../../notebooks/pipeline-03/part1/kernel-metadata.json) identify the mounts. Owners must grant access; no credential is included here.
2. Verify every source/model/configuration hash against the manifest and the package's own manifest before execution. A matching model name is insufficient. Keep original train membership and evaluation labels separate from inference inputs.
3. Recreate the exact GPU environment using an authorized archived runtime or wheel set. The recorded whole-environment freeze has its own hash but is **not a tested portable installer**. Broad project dependency ranges and the Mac CPU lockfiles do not establish Kaggle parity. Private artifact access and a fresh GPU installation remain to be checked in a separate approved ticket.
4. Use the original package's CPU2/preflight4 and approved model verification on the intended hardware. The existing [PIPELINE-03 record](../../notebooks/pipeline-03/README.md) describes the prior run, not permission to execute another one. Notebook metadata enables internet for provisioning; T020 makes no new claim of network-isolated inference testing. Submission inference must remain offline.

The manifest's Docker image IDs refer to locally built images, not pullable registry digests. This handoff does not deliver a verified portable pipeline03 tar archive. Keep these release gaps open instead of treating an image tag or package freeze as successful installation on another machine.

## Refreshing the evidence snapshot

The [snapshot manifest](evidence/v13-20261106-01/manifest.json) records an export timestamp, source SHA256 values, output SHA256 values and the **NOT LOCKED** status. Its `COMPLETE` file pins the manifest; absence means an incomplete write. Source-ledger entries and documents are byte-preserved. Tickets expose only identity, owner, stage, sources, decision, timestamps and look count; they omit designs/results, data rows, raw traces and inboxes. Private receipt bodies remain private and are not embedded.

To reproduce this snapshot, obtain the authorized archived **full** source metadata whose hashes appear in its [export plan](evidence/v13-20261106-01/export-plan.json). Populate a new isolated staging bus with those documents and full ticket files. The committed ticket index is projected metadata and cannot reconstruct the original full-ticket hashes. Never roll back or modify the shared live bus to reproduce an old export. Use the isolated staging path and a new output directory:

```bash
python3 scripts/export_v13_evidence.py \
  --bus outputs/v13-evidence-staging \
  --plan docs/team/evidence/v13-20261106-01/export-plan.json \
  --output outputs/v13-evidence-reproduction
```

The exporter requires the bus mkdir lock, the complete ticket membership and the reviewed input hashes. It rejects changed metadata, unresolved source IDs, unknown ledger fields, path escapes, recognized credential/local-path markers and existing output directories. It never reads models, data, predictions or live inboxes. These checks do not replace manual disclosure review of prose.

For a fresh snapshot, review exactly `PIPELINE-SPEC.md`, `DECISIONS.md`, `SOURCES.jsonl` and every `tickets/T-nnn.json` while holding the shared bus lock. Save a new plan with this schema and hashes of the reviewed bytes, then release the lock and run the command with new plan/output paths:

```json
{
  "schema": 1,
  "created_at": "ISO-8601 time with timezone",
  "source_sha256": {
    "PIPELINE-SPEC.md": "64 lowercase hex characters",
    "DECISIONS.md": "64 lowercase hex characters",
    "SOURCES.jsonl": "64 lowercase hex characters",
    "tickets/T-001.json": "64 lowercase hex characters"
  }
}
```

Include **every** ticket in the real plan. Review all exported text before committing a new versioned directory; never refresh an old snapshot in place. Hash mismatch means the source changed: prepare and review a new plan. A snapshot records decisions as of its timestamp and cannot grant new execution authority. ARCH still owns pipeline lock and ticket decisions.
