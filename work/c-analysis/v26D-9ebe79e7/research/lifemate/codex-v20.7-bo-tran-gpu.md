# v20.7: remove the GPU concurrency cap

User instruction, 11 November 2026: remove the limit of four simultaneous GPU jobs.

- No global or per-session GPU job-count cap remains. This supersedes the count caps in v20, v20.5, v20.6 and older operating instructions.
- Keep one job per account. Under the shared claim lock, check live inventory, claims, quota and required private input access before each push.
- Keep per-job budgets: pilots at most 4 GPU-h; long runs at most 12 GPU-h only after a passed pilot; all retries within the original job budget.
- Keep the promotion and G-gate numbers, calendar, freeze and safety rules unchanged. Preserve jobs started elsewhere.
- More available accounts permit more independent, preregistered experiments; availability alone does not justify a run.
- Historical run receipts and launch scripts describe completed attempts. Do not rerun them or copy their superseded count guards into new launches.
