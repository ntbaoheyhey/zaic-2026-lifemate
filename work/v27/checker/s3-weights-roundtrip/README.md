# LifeMate frozen solution

Run `bash /code/predict.sh` with the supplied test folder mounted read-only at
`/data` and a writable `/result`. Output is `/result/submission.jsonl`.
The container needs one NVIDIA GPU and no network access. `--limit N` selects
a prefix for smoke tests. A restart recovers completed rows without replaying tools.

The agent batches the history and final audio clips, uses the merged Qwen3-4B
Instruct-2507 model with the I10 controller and calls the supplied split's ToolEnv.
There is one ToolEnv per sample. The agent receives only its permitted API results.
Context is at most 16,384 tokens. The internal deadline is 27 seconds and an
independent process watchdog stops sample execution at 30 seconds.

`release.json` records the frozen ASR/LLM identities, conservative parameter counts,
licences, release dates, file hashes, dependency versions and controller settings.
Only inference weights are embedded. No external model is used at inference.

For timing, run `bash /code/start_jupyter.sh`, open port 9777 with token or password `zac2026`,
and run all cells of `predict_notebook.ipynb`. Separate cells fix seeds, load models,
read test cases and execute the same agent. The notebook writes
`/result/jupyter_submission.jsonl`, including integer milliseconds in `time`.
Both entrypoints print model-load and per-sample prediction times. They use the
same decoding, timeout and environment policy; the notebook never copies CLI results.

See `training_code/README.md` for reproduction inputs and source code.
