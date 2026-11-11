# V20.6 initiatives — 11 November 2026

Ranked by speculative ceiling; no estimate is a measured gain. CPU eligibility screens never authorize long training. Every quality pilot retains clean held-outs and actual-call accounting.

## I01 — Current-turn objective, full history as context
Idea: retain every history token as input but supervise only assistant turns after the last user query; train all current calls and terminal output.
Evidence: A03 current exact46.0815% versus all-span38.1238%;182/501 targets are historical; `render_trajectory` deliberately supervises historical assistant responses; r1-apigen-mt-v3 supports response-focused splits, not this exact ablation.
Ceiling: +10–20 points is a bold hypothesis from reducing irrelevant imitation; possible downside is lost dialogue competence and unchanged prefill cost.
Cheapest test: CPU100-source loss-composition and prefix-parity experiment; retain all sources/context and measure removed historical token share before a matched-wall B-base pilot.
Pass rule: CPU history is >=20% of supervised tokens with every current target and causal prefix byte-identical; quality pilot needs current exact and train rollout both >=B03+10 points, H50 no worse by>2, no new execution errors. CPU alone is not a quality pass.
GPU-h: CPU0; conditional paired-recipe pilot<=1.35h, independent initiative budget, no B03 rerun; USER PRE-APPROVED v20.6.

## I02 — Tool-specialist small base before more generic-base fitting
Idea: test an eligible pre-trained Hammer-family tool specialist with native parsing before investing in another generic-base training recipe.
Evidence: r1-hammer-v1 Table2 reports76.05 BFCL overall for4B and function masking transfer; our A03 fit46.08 current exact is weak. Benchmark scores are not Vietnamese state-match scores; base licence, release, architecture and actual parameters remain to verify.
Ceiling: +5–15 points is speculative; weaker Vietnamese or unfamiliar tool format can erase the advantage.
Cheapest test: primary model-card/config/template eligibility screen, then one H50 gold pilot on the fixed clean panel if an eligible model has a compatible non-thinking output contract.
Pass rule: permissive documented licence/release, LLM<5B and combined<6B, lossless native call parsing; quality H50>=B03+5 points with zero execution errors under the same30s watchdog. No long training or BEST promotion from the screen.
GPU-h: CPU metadata0; conditional H50 pilot<=1h; USER PRE-APPROVED v20.6.

## I03 — Lossless JSON compaction of native templates
Idea: remove optional JSON separator whitespace in tool schemas and tool-call arguments while preserving native markers, all schema strings and causal supervision.
Evidence: native templates call `tojson` for each tool; G1 B is9.93M tokens and A two epochs project21.28–25.37h. Whitespace savings may be too small to matter and are not assumed to improve quality.
Ceiling: direct gain unknown, likely0–3; possible indirect benefit only if extra fitting fits the existing wall budget.
Cheapest test: CPU100-source tokenizer comparison with JSON roundtrip, target-action equivalence and no truncation; do not rebuild G1 or alter running jobs.
Pass rule: >=10% total token reduction with identical tool schemas and parsed assistant actions, every current target retained; otherwise close with0GPU. A pass only permits a short training-quality pilot.
GPU-h: CPU0; conditional quality pilot<=1.35h with rollout noninferiority and measured speedup (revised before first launch to match B03 wall exposure; BOARD evidence); USER PRE-APPROVED v20.6.
