# R3 data audit — preserve the frozen expansion gate

R3 measures hinted full successes on samples where unhinted greedy fails. This is model recovery, not necessarily a new supervised target. STaR (Zelikman, Wu, Mu, Goodman, 2022), [official abstract](https://arxiv.org/abs/2203.14465), says “fine-tune on all the rationales that ultimately yielded correct answers”. LifeMate stores actual calls and observations rather than rationales. Whether these add distinct trajectories remains unmeasured until model generation finishes.

After each complete part, run `scripts/r11_audit_rationalization.py` with that immutable output and the verified main trajectories. Repeat on the four-part aggregate. The CPU audit preserves the fixed generator, all frozen runtime hashes, and the 15% expansion gate.

- Verify input equals the original train input exactly; reject extra top-level or step fields.
- Replay each unique accepted trajectory in one fresh ToolEnv; compare every actual call, observation and final hash, including the train gold final state.
- Require every successful distinct hinted call sequence to be present once.
- Report rescued versus already-correct sources, exact gold call duplication, and exact existing training input/step duplication separately. Equality is not semantic equivalence.
- Do not automatically discard gold duplicates: repeated difficult examples may alter weighting. A controlled SFT comparison needs actual R3 results and all R5 prerequisites. No extra training arm is authorized by this audit alone.

CPU2 gold fixtures verify the checker; they do not estimate model recovery or novelty. Full-schema rendering is separately checked by the inference renderer and source-family exclusion.
