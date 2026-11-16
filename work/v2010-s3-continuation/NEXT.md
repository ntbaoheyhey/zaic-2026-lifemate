# Conditional S3 continuation
The S3 first boundary is still running. Do not prepare or launch a resume before its actual saved CONTINUE verdict.

1. Collect with the existing poll_collect.py and score once with v2010_score.py. Record the boundary result first.
2. If continuation_eligible is false, preserve the stop and use the existing I18 conditional handoff. Do not use this route.
3. If eligible, call v2010_score.prepare_resume with current repo, exact parent plan, actual verdict and fresh kaggle/jobs/v20-s3-seg02.
4. The helper explicitly updates stable/runtime code but preserves other measured training/inference files. Current repository source has advanced in five places,so a preflight against current cwd would reject legitimate retained code.
5. Restore the resulting resume plan's exact source once with v208_prepare_public.freeze_source into work/v2010-s3-continuation/seg02-source. This only restores code;it does not prepare public data or inference.
6. Run the existing work/v2010-guard/preflight.py from that source directory,passing the absolute new job path. Use the existing repo Python interpreter and absolute scratch script path. Check exact parent receipt,guard and cumulative budget as usual. Record actual preflight outcome;this handoff does not claim it already passed.
7. Set NOW before launch. Existing guard/launch.py accepts acc15 and the new job,reads retained parent receipt,and checks private inputs/live inventory/quota/claims. Never repeat a push. Record current result fields manually rather than stale test/disk strings from record_launch.py.
8. Full epoch evaluation uses g1-evaluation-input-02 and v2010_epoch.py. No change to guard,8h S3 arm cap,held-outs or promotion.
