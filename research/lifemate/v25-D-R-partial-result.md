# Lane D reward sampling: partial measurement

At 23:05 VN on 14 November, two of the four registered samplers were complete, collected and scored on the Mac. They yielded 98 fixable tasks from 638 tasks with all four rollouts observed. The required threshold is 300. Two peers are still queued, so this is a partial measurement and does not close R or authorize training.

| Pool | Complete tasks | Fixable | All four fail | Greedy solved | Unobserved tasks |
|---|---:|---:|---:|---:|---:|
| Train, clean and cross-fit views | 215 | 15 | 24 | 176 | 2875 |
| Invented synthetic, clean and noisy views | 423 | 83 | 332 | 8 | 3751 |
| Combined | 638 | 98 | 356 | 184 | 6626 |

Fixable means that greedy did not earn reward 1.0 and at least one of three sampled rollouts did. There are 88 distinct fixable source tasks across the two view pools. Missing rollouts remain unobserved. Synthetic sampling prioritizes previously failed sources; these partial scores are not representative generalization estimates.

Both completed jobs preserved their sealed input, model, controller and per-task seed pins. Actual tool calls and final state hashes were replayed locally; evaluation labels and final states were not uploaded. Cards remain off for R after the failed K-P1 pilot.

The synthetic peer that had remained queued was cancelled only after verifying its exact owned notebook session. Its cancellation was acknowledged and its evidence collected before submitting attempt three on another released account. The replacement changes only the job identifier; worker, input pins, seeds and two-hour budget are unchanged. Running jobs were preserved.

Evidence: `outputs/handoff/v22/v25D-R-partial-gate-2305/`, including the explicit provisional status; the two pool score directories named in its input pins; and `outputs/handoff/v22/v25D-queue-relocation-20261114-2303.json`.

The v25.1 allocation remains KB for T2-2 and eligible R1 for T2-4. Tool-card shipping still requires a measured public gain of at least 1.0 over the best no-cards file. No public candidate or final model is implied by this partial result.
