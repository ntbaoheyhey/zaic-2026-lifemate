"""Preserve the original build operation and prepare an explicit rejected-S3 route."""
from pathlib import Path

work = Path(__file__).resolve().parent
original = (work / 'build-s2-final-v279.py').read_text()
old = """s3_review = load(root / 'outputs/handoff/v22/C/v27C-S3-seal-v278.json')
s3_built = load(root / 'outputs/release/v27-s3/final-build-v278/image.json')
assert s3_review['verdict'] == 'GO' and s3_built['sealed']
assert s3_built['release_sha256'] == s3_review['release_sha256']"""
new = """def fallback_route():
    route = {}
    for kind, directory, verdict in [('S3', 'v27-s3', 'NO-GO'), ('S2', 'v26-s2-pre', 'GO')]:
        check_path = root / f'outputs/handoff/v22/C/v27C-{kind}-full-parity-v278.json'
        checked = load(check_path)
        assert checked['kind'] == kind and checked['verdict'] == verdict
        assert checked['separate_checker'] and not checked['producer_metrics_read']
        assert checked['source_commit'] == review['source_commit']
        source_path = root / 'outputs/release' / directory / 'qualification-preparation-v278/source/release.json'
        assert checked['qualified_release_sha256'] == sha(source_path)
        assert checked['parity_sha256'] == sha(root / checked['parity_report'])
        registry = root / 'outputs/release' / directory / 'qualification-rescue-v279/receipt.json'
        assert checked['preparation_receipt_sha256'] == sha(registry)
        if kind == 'S2':
            assert checked['timing_ship_gate_pass']
            assert checked['p50_identical'] == 634 and checked['p30_unexpected'] == 0
            assert checked['notebook_identical'] == 317
            assert checked['timeouts_at_50s'] <= 1 and checked['T4_over_27_5s'] <= 70
            assert checked['qualified_release_sha256'] == review['qualified_release_sha256']
            assert checked['parity_sha256'] == review['full_parity_report_sha256']
        route[kind] = {'verdict': verdict, 'checker_sha256': sha(check_path),
                       'parity_sha256': checked['parity_sha256']}
    return route
fallback = fallback_route()"""
assert original.count(old) == 1
modified = original.replace(old, new)
modified = modified.replace("'status': 'BUILDING_SEALED_S2',", "'status': 'BUILDING_SEALED_S2', 'fallback_route': fallback,")
target = work / 'build-s2-fallback-v279.py'
assert not target.exists()
with target.open('x') as stream:
    stream.write(modified)
print(target.relative_to(work.parent.parent))
