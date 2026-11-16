"""Adapt the proven independent S1b streaming scan to the exact S3 artifact paths."""
import hashlib
import json
import py_compile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
source = root/'work/v27/checker/s1b-tar-scan.py'
target = root/'work/v27/checker/s3-tar-scan-v279.py'
assert not target.exists()
text = source.read_text()
replacements = [
    ('Stream the exact S1 Docker archive','Stream the exact S3 Docker archive',1),
    ('outputs/release/v27-s1b/archive-receipt.json','outputs/release/v27-s3/final-build-v278/archive-receipt.json',1),
    ('outputs/release/v27-s1b/context/release.json','outputs/release/v27-s3/context-v278/release.json',2),
    ('C/analysis-public/v27C-S1b-tar-independent-raw.json','C/v27C-S3-tar-independent-raw.json',1),
    ('    args = parser.parse_args()', '    parser.add_argument("--execute", action="store_true")\n    args = parser.parse_args()',1),
    ('    repo = args.repo.resolve()', '''    repo = args.repo.resolve()
    needed = [repo / "outputs/release/v27-s3/final-build-v278/archive-receipt.json",
              repo / "outputs/handoff/v22/C/v27C-S3-seal-v278.json"]
    missing = [str(p.relative_to(repo)) for p in needed if not p.exists()]
    if missing:
        print(json.dumps({"status": "AWAIT_EXACT_SEALED_S3_ARCHIVE", "missing": missing, "mutated": False, "archive_approved": False}))
        raise SystemExit(2 if args.execute else 0)
    sealed = load(needed[1])
    assert sealed["verdict"] == "GO"
    assert sha(repo / "outputs/release/v27-s3/context-v278/release.json") == sealed["release_sha256"]
    assert load(repo / "outputs/release/v27-s3/context-v278/release.json")["status"] == "sealed"
    if not args.execute:
        print(json.dumps({"status": "READY_FOR_STREAMING_ARCHIVE_SCAN", "mutated": False, "archive_approved": False}))
        return''',1),
]
for old,new,count in replacements:
    assert text.count(old) == count, (old,text.count(old),count)
    text = text.replace(old,new)
target.write_text(text)
py_compile.compile(str(target),doraise=True)
record = {'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'source':str(source.relative_to(root)),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
          'operation':str(target.relative_to(root)),'operation_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
          'status':'PREPARED_NOT_EXECUTED','archive_approved':False,'image_approved':False}
(root/'work/v27/s3-archive-review-preparation.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
