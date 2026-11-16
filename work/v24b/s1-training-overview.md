# LifeMate Solution S1: method and training

This is the fixed S1 stack: F5-c1646 alpha1 with W-PL all5036 epoch 4.
The recorded reference public result is 52.35 with a 50-second watchdog.
Production uses a 30-second watchdog and a 27-second internal deadline.
Qualification measurements and their limits are recorded in the release's
aggregate parity receipt; no RTX 5090 timing is inferred from T4 or CPU results.

## Models and inference

| Component | Base model | Conservative parameters | Licence | Base revision |
|---|---|---:|---|---|
| LLM | Qwen/Qwen3-4B-Instruct-2507 | 4,411,424,256 | Apache-2.0 | cdbee75f17c01a7cc42f958dc650907174af0554 |
| ASR | vinai/PhoWhisper-large | 1,543,304,960 | BSD-3-Clause | b9136a44b5f2ca664bd0b8f74baecf1715f6eeeb |

The conservative total is 5,954,729,216 parameters. Recorded base release dates
are 2025-08-05 and 2023-12-19 respectively. The exact inference-weight hashes,
dependency versions and eligibility records are pinned in `../release.json`.
Only fine-tuned inference weights are embedded; base training models are remote
resources identified by immutable revisions and file hashes.

Whisper batches the current utterance and available historical audio clips to
produce Vietnamese transcripts. The native LLM agent receives the conversation
and the organiser's tool catalog, generates a tool call, executes it through
one split-supplied ToolEnv per sample, and consumes the returned result before
continuing. Decoding is greedy with seed 2026, at most ten steps and 256 generated
tokens per step. The context limit is 16,384 tokens. The runner returns actual
executed calls and their environment state hash. The 27-second internal deadline
and independent 30-second watchdog retain completed calls. S1 does not use tool
cards. The CLI and notebook use the same frozen inference functions.

## Data and adaptation

The LLM uses rank-64 LoRA adaptation through the recorded I13 stage, five C2
segments and the F5 segment. F5 uses learning rate 5e-5, gradient accumulation 2,
warmup ratio 0.03 and seed 2026. The selected checkpoint has seen 1,646 sources,
with 819 completed updates from 823 attempted updates and four skipped updates.
The final alpha1 merge preserves the untied input embedding and output head;
the executed merge receipt binds the original base, adapter and output bytes.

The nominal F5 epoch contains 1,899 GOLD_ALL rows, 1,545 NOISY_ALL rows, 450
program-replay rows and 250 masked train-derived rows. These nominal counts do
not claim the realised mixture of the selected partial epoch. The historical
pool name REPLAY_PUBLIC refers to program-invented tasks, not test examples.
No later lane-C synthetic batch contributes rows to this S1 checkpoint.

The source snapshots include the recorded generation and preparation code.
Program replay supplies program-invented tool tasks; masked rows derive from
training rows. The noisy pool uses the pinned crossfit ASR provenance. The
reproduction manifest records exact resource membership, hashes and each
stage's original command, environment and seed. The generation process of
later lane-C synthetic batches is not part of the S1 training recipe.

The ASR is fully fine-tuned on all 5,036 training clips for four epochs. The
manifest records its original one-plus-three epoch chain and inference export.
Public/private test audio, transcripts, labels and final states are not training
inputs or embedded resources. The fixed S1 ASR remains the epoch-4 export.

## Reproduction inputs

Follow the ordered stage instructions below and verify every resource against
`reproduction.json`. Each stage lists its download URLs, immutable revisions,
file hashes, seed, dependencies and exact commands. Keep resources immutable
after the submission deadline and shared with the Zalo AI Challenge 2026 group
where private access is required. Training reproduction may use the network;
inference runs offline. Restore `Dockerfile.txt` to `Dockerfile` where the
recorded stage's setup instructions require the original descriptor name.

The dossier documents the executed training chain and exact source bytes. It
does not claim an independent full retraining run.
