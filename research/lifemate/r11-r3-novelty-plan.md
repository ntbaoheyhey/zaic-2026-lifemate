# R3 data audit — preserve the frozen expansion gate

R3 measures hinted full successes on samples where unhinted greedy fails. This is model recovery, not necessarily a new supervised target. STaR (Zelikman, Wu, Mu, Goodman, 2022), [official abstract](https://arxiv.org/abs/2203.14465), says “fine-tune on all the rationales that ultimately yielded correct answers”. LifeMate stores actual calls and observations rather than rationales. Whether these add distinct trajectories remains unmeasured until model generation finishes.

After each complete part, run `scripts/r11_audit_rationalization.py` with that immutable output and the verified main trajectories. Repeat on the four-part aggregate. The CPU audit preserves the fixed generator, all frozen runtime hashes, and the 15% expansion gate.

- Verify input equals the original train input exactly; reject extra top-level or step fields.
- Replay each unique accepted trajectory in one fresh ToolEnv; compare every actual call, observation and final hash, including the train gold final state.
- Require every successful distinct hinted call sequence to be present once.
- Report rescued versus already-correct sources, exact gold call duplication, and exact existing training input/step duplication separately. Equality is not semantic equivalence.
- Do not automatically discard gold duplicates: repeated difficult examples may alter weighting. A controlled SFT comparison needs actual R3 results and all R5 prerequisites. No extra training arm is authorized by this audit alone.

CPU2 gold fixtures verify the checker; they do not estimate model recovery or novelty. Full-schema rendering is separately checked by the inference renderer and source-family exclusion.

## R19: terminal/continuation consistency (CPU first, after R18)

Recorded48 R3 sources contain70 hinted rollouts missing expected calls;69 stop with an empty one-token response while turn/call/time budgets remain. This is a measured behavior, not its cause. ReAct (Yao et al.,2022), https://arxiv.org/abs/2210.03629, says action-plan tracking can help interleaved action generation; it does not establish that a reminder improves this model.

Before any extra model arm, group the existing rendered main/R4 pairs by exact prompt, without labels in the grouping key. Measure conflicting terminal versus continuation completions and different continuation targets. Verify renderer and dataset hashes and train partitions. Control is the existing frozen recipe; keep criterion for a data correction is an exact conflicting prompt with replay evidence that one target is invalid. No conflicts means close this CPU branch without recipe or sampler changes. A future model arm requires a separately frozen train-heldout control and quality gate after R3/R7; this audit does not authorize a runtime change.

