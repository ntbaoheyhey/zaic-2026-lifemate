# C5: changed-sample collection readiness

Status: CPU helper ready at commit `6b1d769a`; no candidate has passed its dev gate, so no public rerun or output file is authorized by this receipt.

`c_public_splice.changed_samples` compares every current and history clip to the frozen W-PM traces. Both complete clip coverage and unique source membership are required; any transcript change schedules the entire affected sample. It neither produces labels nor changes speech. The helper's no-change compatibility receipt is quarantined in `analysis-public/c5-splice-baseline-receipt.json`. Unit tests also cover missing/extra clips and history-only changes.

After a C5 dev pass, stage the candidate's complete ASR transcripts under `C/analysis-public/` and record their hash, chosen flag, exact W-PM export, and all runtime timings. Determine changed sample IDs using the helper and retain that list only inside this quarantine. Request A's LLM rerun through C2A with the list path/hash and the candidate speech path/hash. The LLM, alpha, tool runtime, controller and inference code must match the selected baseline. No hand-written replacement tool calls are allowed.

Collect A's actual-call journals and replacement predictions for exactly those IDs. `splice_bytes` uses each replacement row verbatim and retains all other baseline row bytes and ordering. The existing strict JSONL reader rejects missing final newlines, malformed JSON and duplicate keys. Require exact changed-ID coverage with no extras or duplicates. Validate the merged file with the official kit, verify actual tool calls and unchanged runtime identity, and count empty calls against the frozen baseline. This helper intentionally does not assert those external checks.

All public outputs, sample IDs, transcript changes and receipts remain in the quarantine. The user uploads a file only after the dev gate, measured latency feasibility, identity checks and kit validation. Any submitted score remains unreported until supplied by the user; adoption requires current best plus0.30. No public score or shipping benefit is inferred from compatibility checks.
