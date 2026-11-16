superseded by codex-v20.md (v20.4)
# v20.3 follow-up: you are also the research lead (deep self-directed research)

This is an addition to v20, v20.1 and v20.2. It **does not loosen any gate, GPU cap, safety rule or calendar line.** Apply it now:
1. Add one line to V20-NOW: "v20.3 research lead active".
2. Create `outputs/handoff/v20/RESEARCH-V20.md` and `outputs/handoff/v20/SOURCES.jsonl`.
3. Commit.
4. Continue: research runs **in parallel** with the G0/G1 jobs, never instead of them.

## Why this exists (context)

- The user's target is **public 90**. BEST is a035 at **32.65**. The public top 10 are above 90 in the same < 6B group; 40 does not even reach the top 100.
- **The final ranking uses the private test** (released 20/11, results due 23/11). The solution is due 16/11 23:59 VN. Gains must generalise, including to apps we have never seen.
- The audit before v20 found the strongest lead: **the model never fit its own training data.**
  - main200 scores 50 on its own train samples.
  - Teacher-forced exact next action is 65%.
  - Training was about 1 epoch, LoRA on the last 16 layers, with an NF4 base merged into FP16.
  - Only 1,081 of 1,545 samples were used.
  - Qwen3.5-4B has no fast T4 kernels, so every rollout or selector timed out.
  - v20 tests this with G0 (overfit-100), then G1 (full fit), G2 (5–10k verified synthetic tasks), and G3 (final model).
- **That plan was written by a reviewer who looked at the repo for one hour. You have the whole repo, the data and the kit.** The user knows you reason very well and wants you to own the question "how do we get from 33 to 90?", not just execute a list.
- v19 failed in the opposite way: about 60 micro-audits of frozen data that never changed a decision. **Research here means questions whose answer can change what we train, generate or ship this week.** It does not mean more censuses of frozen data.

## Your research mandate

### R-1. Find out what a 90-point system must look like (first; due 11/11 08:00 VN)

Write a 1-page **Direction memo** at the top of RESEARCH-V20.md answering:

1. **What must be true for 90?** Compute it from our own numbers:
   - the gold-text agent score needed;
   - the ASR CER needed;
   - the state-match rate needed;
   - the per-call F1 needed;
   - how score falls with the number of calls (it falls from 0.53 for 1 gold call to 0.09 for 5).

   Which of these is furthest from target?
2. **What do strong teams most likely do differently?** Reason from the task, the kit, the data and the literature.
   - Examples to consider: full-parameter or high-rank fine-tuning; many epochs; much larger synthetic data built from the kit's app code; a different base (Qwen3-4B-Instruct-2507, other < 5B tool-calling models with strong BFCL multi-turn scores); a better Vietnamese ASR; structured decoding; verification loops inside the sandbox env.
   - Rank the candidates by evidence.
3. **Is anything in our pipeline structurally capping us?** For example: per-decision rows instead of whole trajectories, demo selection mismatch, prompt length, quantization, the controller's stop rules, the tool-list format, the history rendering, the timezone/date handling, the argument normalisation. Give the evidence for each.
4. **Your recommended plan.** Keep G0→G3, or change them, and say exactly what you would change.

You **may revise** G1/G2/G3 recipes (data mix, epochs, rank, LR, base, masking share, teacher choice, packing) **without asking the user**, if:
- the memo gives the evidence;
- the change keeps the gate numbers, the GPU caps (≤ 4 jobs, a pilot ≤ 4 GPU-h before any long run, long runs ≤ 12 GPU-h) and the calendar.

Record each revision as a BOARD row with "revised by R-1: reason".

### R-2. Standing research questions (work them whenever a GPU job is running)

For each question, read **primary sources**: the paper itself, plus the official code or model card when it exists. Write one SOURCES.jsonl line per source: `id`, `title`, `url`, `year`, `what it measured`, `the number`, `how it transfers to us`, `counter-evidence`.

Start here; add your own questions freely.

1. **SFT recipes for multi-turn tool calling with 1.5–8B models.**
   - Sources: APIGen and APIGen-MT / xLAM-2, ToolACE and ToolACE-2, Hammer (function masking), BUTTON, Magnet, Granite function-calling, Qwen3 tool-use docs.
   - Find: epochs, LR, LoRA versus full fine-tuning, rank, data size versus multi-turn accuracy, loss on all turns versus the last turn.
2. **Fine-tuning hybrid linear-attention models** (Qwen3.5 / Gated DeltaNet):
   - which modules to target;
   - whether LoRA on the linear-attention projections is needed;
   - known training/inference numerical gaps without FLA kernels on T4.

   This decides the G0 recipe.
3. **RL or rejection sampling with verifiable rewards** (Tool-N1, ToolRL, GRPO for tool use, STaR / ReST / RFT): is any variant feasible within ≤ 4 GPU-h on 2×T4 with our state-hash reward, after G1? What gain is reported at 4B scale?
4. **Inference-time gains inside the 30 s budget:**
   - sampling N trajectories in **cloned sandbox ToolEnvs** and committing the majority final state (self-consistency on state hash);
   - schema-constrained decoding;
   - a validation/repair step before committing a call.

   Check the rules: only committed calls are recorded, and every actual call counts. Estimate A30 latency.
5. **Unseen apps and the private test:** schema-reading generalisation (Hammer masking, description-only prompts), and how the papers measure zero-shot tool generalisation. Design our cheapest honest proxy that does not use public data.
6. **Vietnamese ASR** (PhoWhisper, Zipformer RNNT, Qwen3-ASR-1.7B, Whisper turbo): CER on synthetic or TTS speech, entity and number handling, contextual biasing with names from visible state, licences, and parameter budget against the LLM.
7. **Teacher choice for G2:** Qwen3-30B-A3B-Instruct-2507 versus Qwen3-32B versus other open teachers that fit 2×T4. Cover throughput, tool-calling quality and licence terms for synthetic data.
8. **Anything else** you judge to have ≥ +5 points of ceiling. You are expected to find directions the reviewer missed.

### R-3. From research to experiment (the gate ladder, unchanged in spirit)

Research → direction → short experiment → develop only after every gate passes.

A new idea from your research enters BOARD as a **pre-registered pilot** with:
- hypothesis;
- the evidence (SOURCES ids);
- ceiling estimate;
- the cheapest test (CPU or ≤ 1 GPU-h preferred, ≤ 4 GPU-h maximum);
- a fixed pass rule.

Rules for pilots:
- You may launch it without asking the user if it fits inside the 4-job cap and does not delay G0/G1/G3.
- Long training (> 4 GPU-h) only follows a passed pilot.
- Priority is by ceiling: ≥ +10 first, then ≥ +3. Small knob tweaks only when nothing bigger is runnable.
- Never use public predictions, utterances, audio or states for training, demos or tuning, and never tune per ID.

## How to research well (quality bar)

- **Depth over volume:** at least 2 primary sources per question, including counter-evidence. Quote the exact table number you rely on. Distinguish "the paper measured X" from "we infer Y".
- **Every finding ends with a decision line:** "→ changes / does not change: G1 recipe / G2 data / ASR / inference / nothing". A finding with no decision line is not finished.
- **Read our own code as a primary source too.** Bugs in our trainer, renderer, controller or scorer are the highest-ceiling findings. G0-BUG is research.
- Write results into RESEARCH-V20.md (sections R-1, R-2.1 … R-2.8, plus new ones). Write one V20-FINDINGS line per confirmed or refuted claim.
- Web research is allowed and expected. Never upload repo code, data or anything from the competition to external services.

## Time split

- Keep GPUs busy with the gated plan first. Research fills every minute a job is running.
- Research is exempt from the v20 "3 audits per day" cap **only** when it can change a G-gate, recipe, data or shipping decision. Re-auditing frozen v19 data is still capped.
- Report to the user only for the Direction memo (≤ 8 Vietnamese lines: "what 90 needs, what I changed, why") and for any finding that changes the plan. **After reporting, continue working** (v20.2).
