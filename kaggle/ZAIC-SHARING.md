# Automatic private ZAIC sharing

Standing user instructions: 05/11/2026 scopes sharing to ZAIC and grants Editor for both notebooks and datasets; 06/11/2026 requires new resources to appear in the ZAIC group immediately. Keep resources private and account-owned, then attach group access through Kaggle SDK IAM. No repeated permission request or browser step is needed while existing credentials work.

- Group: **Zalo AI Challenge 2026**, slug `zalo-ai-challenge-2026`, ID `5572999`.
- Roles: `CANONICAL_ROLE_EDITOR` for both dataset and notebook. Preserve other existing principals, roles and ownership.
- Authenticate each account separately from the ignored `kaggle/accounts.local.json` mapping and its external credential directory. Use `IntrospectToken` to verify active credentials and that the authenticated username equals the resource owner. Never print, copy into notebooks, or commit credentials.
- After each private dataset creation/version and notebook push, save the returned resource/version IDs. Resolve metadata with `ApiGetDataset` or `ApiGetKernel`; require the expected ID/owner and `isPrivate=true`.
- Read `GetIamPolicy`. Add group5572999 to the existing Editor member list through `SetIamPolicy`, preserving all existing Editor members and other role bindings. If already Editor, avoid an extra write.
- Read IAM and metadata again. Require the target group ID, name and slug; Editor access; unchanged owner; preservation of all previous principals; and private status. Save before/request/after verification receipts under the job outputs. Sharing failure is an unfinished publication step; reconcile the existing resource without pushing a duplicate notebook or cancelling a running job.
- This applies only to the exact ZAIC notebook/dataset being created or updated. Do not bulk-share unrelated account content. Group sharing does not authorize public release, portal submission, a new GPU job or training outside its approved ticket.

Verified implementation evidence: `outputs/kaggle/group-sharing-20261105-01/share_zaic_editor.py`, `share_records.py` and `REPORT.md` (179 private ZAIC resources; 1,432 cross-account reads). The scoped T039 follow-up and IAM receipts are in `outputs/v13-eng/zaic-sharing-rule-01/`. These are local ignored operational artifacts, not committed credentials or training data.

TRAIN-only targets are allowed on private Kaggle by the separate user authorization at `outputs/handoff/v13/TRAIN-TARGET-AUTHORIZATION.json`. Evaluation labels from dev, validation and public remain excluded. Keep exact ticket/package review, fresh claims and source-access checks.

## Additional authorized accounts, 11 November 2026

The user explicitly added acc11–acc13 and requested private-data access without group membership. Grant scoped Viewer access directly to these authenticated users when a required source is not readable; verify metadata and an actual small-file read using each target account. Preserve privacy, ownership, all other principals and the standing competition group Editor permission. This authorizes access to required LifeMate sources, not unrelated resources or public release. New job inputs still need individual checks.
