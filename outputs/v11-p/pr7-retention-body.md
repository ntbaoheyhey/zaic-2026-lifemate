LifeMate selects main checkpoint-000200 + E5 + ASR2 as BEST from the verified Kaggle T4×2 / FP16 / pip evaluation. On 152 dev-A audio samples, the score rises from 22.730263 to 27.404971 (+4.674708), timeouts fall from 10 to 3, and correctly empty predictions rise from 3 to 6/11. CI95 is [-0.274671, 10.176261]; promotion follows the specified delta ≥ 2 and timeout/empty guards. Public results are corroborating evidence only.

The pipeline preserves one ToolEnv per sample, actual execution journals and the 30-second watchdog. Scoring checks input, source, model and runtime provenance. The deployed FP16 headers contain 4,539,265,536 LLM elements plus 782,426,112 ASR elements, totaling 5,321,691,648. Dev-B usage remains 2/6 and validation usage 0/2.

Pipeline-02 provides the three audited public notebooks and collector. Its inference/model files match the measured V2 package; fresh collection reproduces S's exact 634-line submission SHA with make_submission and validation PASS. Docker build, structural CPU checks and tar SHA verification pass. GPU execution inside Docker and A30 latency remain unmeasured.

Opt-in retrieval experiments compare main E5 with BM25, a call/empty quota calibrated only on disjoint train-heldout, and one standard E5 anchor within the same 2,048-token budget. Heldout evidence does not support the prescribed confident-empty exception, so it is disabled. Gold must gain ≥ 1 before audio; audio must pass the fixed gain, confidence-interval and false-empty guards before Kaggle confirmation. These scripts do not change default inference.

A separate frozen MMR0.7 + max-one-empty selector reproduces all 299 heldout gold/cached-ASR retrieval selections from its CPU experiment. It improves demonstration tool coverage from 302 to 311/421 on gold and 272 to 285/416 on cached ASR, while reducing empty demonstrations from 81/94 to 69/76. Its agent screen is queued after the mandatory P2/P3/P4 work. The older ASR cache and retrieval-only results do not establish agent score gains.

Kaggle retention follows the current v11 rule: gain ≥ 2 points, no increase in timeouts, correct empty predictions down by at most two, and no execution errors. Historical v7 reports and their scorer remain unchanged.

The Kaggle runner shares one model worker between the control and up to three qualified arms. Its scorer requires all 152 ordered results per arm, frozen upload hashes, worker arm/policy tags, exact runtime and actual-call evidence. CPU integration in the pinned Kaggle runtime passes two sanitized inputs across all four arms: eight ToolEnv instances, eight actual calls and matching prediction/journal/state records. LLM and ASR are stubbed for this integration check; it establishes neither quality nor latency.

Mac screens use an atomic shared lock, a 6,900-second process-group budget plus termination grace, and 120 GiB start / 60 GiB stop disk floors. Private Kaggle claims, label-free uploads, immutable outputs and append-only findings preserve operational provenance. No retrieval Kaggle run has been launched.

Validation: 730 full unittests with LIFEMATE_DATA_ROOT and Ruff check PASS. Existing V2 passed CPU2 and four-layout preflight; final retrieval staging must repeat its own preflight before push. Data, predictions, weights and credentials stay outside Git. This PR remains draft; no final-candidate or A30 claim.

