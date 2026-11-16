# Exact S3 archive content review

Use only after `s3-tar-scan-v279.py`, `s3-k3-import-v279.py` and
`s3-static-v279.py` complete on the exact sealed archive. The prepared classifier
is not a substitute for inspecting a new match. Do not display credential-like
literals in chat or copy evaluation payloads into the image.

`checker/s3-content-v279.py --execute` writes its initial report exclusively. It
returns2 and NO-GO if any candidate lacks a classification. Preserve that file.
Each unresolved entry identifies the exact layer, path, content hash and stable
fingerprint; inspect the bytes for that layer version, including deleted versions.
Do not classify a different version of the same path by association.

After learn-first diagnosis and actual inspection, a separate manual-review JSON
under `outputs/handoff/v22/C/` may provide:

```json
{
  "raw_report_sha256": "SHA256_OF_EXACT_S3_RAW_SCAN",
  "archive_sha256": "SHA256_OF_EXACT_ARCHIVE",
  "rows": [
    {
      "fingerprint": "EXACT_UNRESOLVED_FINGERPRINT",
      "verdict": "BENIGN",
      "reason": "Specific evidence-backed explanation of the literal match",
      "evidence": {
        "outputs/handoff/v22/C/REVIEW_EVIDENCE.json": "SHA256_OF_RETAINED_INSPECTION"
      }
    }
  ]
}
```

Use a new output path for the single justified retry:

```sh
.venv/bin/python work/v27/checker/s3-content-v279.py --execute \
  --manual-review outputs/handoff/v22/C/v27C-S3-content-manual-v279.json \
  --output outputs/handoff/v22/C/v27C-S3-content-v279-r02.json
```

Every manual row must match an unresolved fingerprint; unused or duplicate rows
are rejected. Every evidence file must exist within the repository and hash to
its pin. A true prohibited payload is a release failure, not a benign match.
Do not invent classification evidence or loosen the frozen source to bypass it.

Pass the exact GO report to C4 using `s3-final-v279.py --execute --content-review
outputs/handoff/v22/C/v27C-S3-content-v279-r02.json`. Both scripts default to
read-only readiness without `--execute`; missing artifacts cannot create approval.
