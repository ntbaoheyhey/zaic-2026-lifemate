# Teammate schema and the trainer boundary

Lane C converts at intake; the teammate may return the default train-like schema.
Use `examples/teammate-format-5.jsonl` as executable examples. Do not duplicate them.

| Field | Required meaning | Trainer destination |
|---|---|---|
| id | Unique invented source ID, not an evaluation ID | id, parent_id |
| audio_text | Clean current request | final user message with existing prefix |
| audio_text_asr | Optional nonempty noisy current request | separate `:noisy` row |
| context | current_time, timezone, installed_apps mapping app → tools, optional profile/location | system context; tool specs filtered to installed tools |
| history | user entries with audio_text; assistant entries with text/tool_calls/tool_results | native historical messages and tool results |
| environment | Full invented `_meta` + app state; default is BEFORE history | validator only; never model-visible |
| label.tool_calls | Ordered `{name, arguments}` objects | assistant function calls |
| label.tool_results | Optional exact stored current results | compared with real replay; replay results rendered |
| state_hash_final | Required SHA-256 from env.get_state_hash() after history and current calls | verification sidecar only |
| meta | app/family/provenance and optional read_uses | verification sidecar only |

`meta.environment_stage` defaults to `before_history`: replay history exactly once,
compare every stored tool_result, then run the label. For a post-history snapshot,
set it to `current` and also include `history_environment` (the original snapshot).
The validator replays that history and requires its complete state to equal environment.
Official train-30 examples are post-history snapshots, exactly as the trainer sees
state. Their privileged reference-only self-test does not accept them as new synthesis.
Do not recreate history by replaying writes against those post-history snapshots.

`examples/synth-format-5.jsonl` contains five retained U2 message rows. Their messages,
tools and first_current_message match the original accepted assembly rows exactly.
The portable envelope also includes `validation_row` with the source schema so
`--format trainer` can check replay. Bare messages without that sidecar cannot be
validated for state correctness and are rejected (TRAINER_REPLAY_SIDECAR).
Trainer consumes: id, parent_id, kind, messages, tools, first_current_message,
function_masked=false. Validation state/meta never appears in messages or tools.
The system text and rendering come from the existing lane A pipeline.

Run `python tools/convert_to_trainer.py accepted.jsonl --output trainer.jsonl --noisy`.
The clean row is kind=program; the noisy row is kind=noisy, id=`id:noisy`, same parent,
target calls and observations. History audio_text_asr is substituted when provided;
otherwise that historical utterance stays clean. This follows the NOISY pool view
construction, without dropping intent or changing targets. Hold out source groups
before making views; a source's clean/noisy twins must never cross the split.

Read minimality: a retrieved scalar must feed a later call, or `meta.read_uses` must
explain a condition/report/clarification. For example, a condition record has
`{"call":0,"purpose":"condition","path":["items"],"op":"length_eq","value":0,
"decision":true,"explanation":"No matching record exists; do not write."}`.
Paths index the actual replay result. Supported predicates: eq, length_eq, gte.
Use purpose=clarify for an ambiguity leading to a terminal ask. For an explicitly
requested read-only answer, purpose=report requires an explanation. These declarations
are machine-checked for result consistency; intent/slot/condition correctness still
needs the 20-row human/agent intake audit. Static validation cannot prove semantics.
Repeated calls reject. Each write must matter to complete raw state when removed;
raw comparison catches free-text writes the official canonical hash intentionally omits.

Checks report stable reason codes: schema/fields, tool installation, argument
required/type/enum/range/extra, history/result/state/hash mismatches, duplicate calls,
redundant writes, unused reads, leakage, exact/near text duplicates and train sentences.
Near duplicates use normalized token Jaccard ≥0.8 and sequence ratio ≥0.90.
Exact train-sentence checks use SHA-256 hashes of every train user sentence.
The official public_transit app namespace is permitted; evaluation identifier strings
are rejected. Train references are examples only and fail normal synthesis intake.
This toolkit proves execution and conservative minimality, not natural language truth.
