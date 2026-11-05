# R5 bounded pilot runtime prerequisites

This plan uses current main + verified R3/R4 training inputs. It does not authorize full training or launch before R3 and R7 finish.

The legacy MLX training runner is not suitable unchanged: `completion_trainer.py` calls `model.train()` on the entire model, and its evaluation restores that blanket mode. It also tracks best validation loss and uses loss patience for stopping. R7 may require frozen-prefix eval mode, and v11 requires checkpoint selection by heldout150 agent score. `train_lora.py` verifies an allowlisted base checkpoint and older state/bundle schema; R5 must pin the converted fine-tuned main checkpoint instead.

Before a pilot:
- Require R7 finite gradient, adapter-only update and complete-prompt feasibility. If frozen-prefix mode succeeds, preserve it at training start and after any evaluation; never place frozen layers after trainable inputs in a non-differentiable kernel mode.
- Pin main model/tokenizer bytes using the verified conversion manifest, plus data, source code, sampler and optimizer settings. Verify parameter limits including adapters.
- Choose a fixed update budget from measured whole-prompt feasibility, not heldout loss; obey the existing ≤1h Mac / ≤2 GPUh pilot limits. This choice is pending measurements, not permission to train a full epoch.
- Freeze complete training trajectories and empty prevalence using train only. Report the R3 restoration/cap yield and duplicate weights explicitly. Do not shorten prompts or use label-aware tool filtering in SFT inputs.
- Save adapters at predetermined update boundaries; retain exact optimizer/RNG/cursor provenance if resumable. Training loss may diagnose numerical failures but cannot select the final checkpoint or trigger patience stopping.
- Compare candidate and main using the same frozen train-heldout150 agent protocol. Require paired CI95 lower bound >0 before merge/export and handoff to P. Existing fastE5 heldout and main loss-smoke results are not main agent controls.
- Use current retained E5 unless P has retained BM25 by then. If the retained prompt changes, rerender and use a matching control before drawing conclusions.

No BEST, submission, or shared P state writes. No main trainer or model edits while R3 generation is running.

Implementation milestone: scripts/r11_pilot_trainer.py is a library only. It implements fixed updates/checkpoint boundaries, frozen-prefix mode, a pinned warmup/cosine schedule with a10%floor, finite adapter-only updates, and optimizer/RNG/cursor resume. CPU synthetic LoRA tests establish exact resume and unchanged frozen parameters;717fulltests/Ruff pass. This does not establish main-model runtime feasibility. A launch wrapper must verify all R3/R7/model/data/prompt gates, count parameters, account total supervisor time including failed segments, and export adapters for a matching heldout150 agent evaluation. No job is launched by importing the library.

Export preparation: scripts/r11_pilot_export.py exports only predetermined fixed-update boundaries from verified optimizer checkpoints. The caller provenance must pin model_path/model_identity, lora_config, and independently audited base_parameter_count/asr_parameter_count. Export checks finite paired LoRA ranks and parameter limits, writes the standard MLX files atomically, and records that no checkpoint was selected or quality gain established. The actual trainer-to-stock-loader CPU roundtrip preserves outputs; the full suite has735passing tests. Main-model inference and heldout evaluation remain pending R3/R7 and a gated launch wrapper.

Agent-evaluation preparation: `scripts/r11_evaluate_adapter.py` verifies a predetermined exported adapter and derives its arguments from the frozen main control plan, changing only the output path. It attaches through the stock MLX loader once, resets the cache, uses eval mode and the unchanged live ToolEnv agent loop, and rejects anything except the exact frozen train-heldout150 set. Adapter/report/control/source hashes enter run metadata. CPU tests verify changed outputs, restoration after failure and stale-export rejection;759fulltests/Ruff540 pass. This is an evaluation wrapper, not pilot authorization or a quality result.
