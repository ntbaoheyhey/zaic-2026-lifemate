"""Reuse the proven raw-log diagnosis for the fixed primary c720 selection."""
import py_compile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
s=(root/'work/v27/diagnose-selected-s3-v279.py').read_text()
s=s.replace("repo / 'outputs/release/v27-s3'","repo / 'outputs/release/v27-g1d-c720'")
s=s.replace("'qualification-rescue-v279/receipt.json'","'qualification-v279/receipt.json'")
s=s.replace("'qualification-preparation-v278/source'","'qualification-v279/source'")
s=s.replace("'work/v27/public/v26a-g1d-first-public-01/public.jsonl'","'outputs/public/v27.9-mon/15-g1d-c720.jsonl'")
s=s.replace('v27C-selected-S3-diagnosis-v279.json','v27C-c720-diagnosis-v28.json')
s=s.replace('diagnostic-selected-S3-v279.json','diagnostic-c720-v28.json')
s=s.replace("'full_log_review': log_review,", """'v28_p50_permitted_prefix_count': sum(r['strict_call_prefix'] and r['stop_reason']=='hard_timeout' and r['watchdog_fired'] is True for r in p50_differences),
    'v28_p50_identity_pass': len(p50_differences)<=3 and all(r['strict_call_prefix'] and r['stop_reason']=='hard_timeout' and r['watchdog_fired'] is True for r in p50_differences),
    'v28_notebook_identity_pass': not notebook_differences,
    'v28_p30_pass': p30_report['production_evidence_pass'],
    'full_log_review': log_review,""")
s=s[:s.index("print(json.dumps({key: report[key]")] + """print(json.dumps({key:report[key] for key in ('status','p50_identical','p50_difference_reasons','p50_timeouts','p30_unexpected_equals_reference','p30_production_issues','notebook_cli_mode','v28_p50_permitted_prefix_count','v28_p50_identity_pass','v28_notebook_identity_pass','v28_p30_pass')}))
print(json.dumps({'p30_unexpected':len(p30_unexpected),'notebook_differences':len(notebook_differences)}))
"""
target=root/'work/v27/diagnose-c720-v28.py'
assert not target.exists()
target.write_text(s)
py_compile.compile(str(target),doraise=True)
print('Prepared raw c720 diagnosis; no source or selection change.')
