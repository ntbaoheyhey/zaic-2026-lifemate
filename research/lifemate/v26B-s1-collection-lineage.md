# Corrected S1 collection lineage

The completed third attempt of corrected paired shard one could not be collected:
the operational collector always loaded the second-attempt preparation receipt
and rejected the third attempt before authentication or download.

The collector now calls `scripts/v24_release_lineage.py`. It follows the recorded
third-to-second-to-registered-first chain and verifies every notebook hash, source
and qualified-release pin, unchanged plan except job label, unchanged inputs and
budgets, and each predecessor's queued-only terminal retirement. Notebook bytes
must differ only by the job label. Attempts above three remain rejected.
No inference source, weights, qualification gate or GPU job changed.

The existing completed job was collected successfully on 15 November at 05:46 VN,
within 30 minutes of completion. Original collector bytes and stopped driver
receipts are retained in the corrected release's `collector-lineage-repair/`
directory. Collection alone does not establish full parity or release readiness.

Validation: three targeted tests cover three valid chains and fourteen invalid
or incomplete chains. The complete suite passed 2,148 tests with 48 skips; Ruff
passed on `src scripts tests`. An overly broad `ruff check .` also inspected
untracked operational snapshots and reported existing style findings; those
immutable notebook payloads were preserved.
