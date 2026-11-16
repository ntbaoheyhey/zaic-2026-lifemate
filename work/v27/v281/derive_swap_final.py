"""Adapt only the score and five-job registry bindings of the proven C4 checker."""
import ast
import sys
from common import ROOT, HERE, sha, write, now
from derive_swap_tools import transform


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def prepare(key):
    assert key in ('s81', 's82', 's83')
    path = ROOT / 'work/v27/checker/c720-final-v28.py'
    text = path.read_text()
    text = replace_once(text, "'scores': croot / 'v27C-c720-scored-reference-v279.json',", "'scores': croot / 'v27C-KEY-score-v281.json',")
    text = replace_once(text, "    evidence = {}\n", "    evidence = {}\n    from swap_policy import require_final_choice, require_intake\n    require_final_choice('KEY')\n    intake = require_intake('KEY')\n")
    start = text.index("    for path, pin in records['scores']['evidence'].items():")
    end = text.index("    assert manifest['status']", start)
    text = text[:start] + "    assert records['scores']['sha256'] == intake['selected']['sha256']\n    assert records['scores']['public_score'] == intake['selected']['score'] >= 58.83\n" + text[end:]
    start = text.index("    selection_path = REPO / records['parity']['preparation_receipt']")
    end = text.index("    assert set(raw_parts)", start)
    replacement = '''    from parity_contract import checked_plan, source_check_path
    source_review = read(source_check_path('KEY'))
    assert source_review['verdict'] == 'GO' and source_review['separate_checker']
    assert sha(source_check_path('KEY')) == records['parity']['source_checker_sha256']
    registry = read(REPO / 'work/v27/v281/parity-registry.json')
    jobs = [row for row in registry['jobs'] if row['candidate'] == 'KEY']
    assert len(jobs) == 5
    raw_parts = {}
    for item in jobs:
        _, _, receipt, job_plan, plan_review = checked_plan('KEY', item['job'])
        collected = REPO / 'outputs/kaggle' / item['job'] / 'collected'
        collection = read(collected / 'collection.json')
        raw_check = croot / ('v27C-' + item['job'] + '-raw-v281.json')
        checked_raw = read(raw_check)
        assert checked_raw['verdict'] == 'GO' and checked_raw['separate_checker']
        assert sha(raw_check) == records['parity']['raw_evidence'][item['job']]['raw_checker_sha256']
        assert sha(collected / 'collection.json') == records['parity']['raw_evidence'][item['job']]['collection_sha256']
        assert collection['remote_status'] == 'COMPLETE' and collection['notebook_version'] == 1
        for name, pin in collection['files_sha256'].items():
            assert sha(collected / name) == pin
        assert sha(collected.parent / 'launch/plan.local.json') == receipt['plan_sha256'] == plan_review['plan_sha256'] == collection['plan_sha256']
        assert sha(collected.parent / 'launch/kernel/notebook.ipynb') == receipt['notebook_sha256'] == plan_review['notebook_sha256'] == collection['notebook_sha256']
        assert sha(collected / 'qualified-release.json') == records['parity']['qualified_release_sha256']
        mode, shard = job_plan['mode'], job_plan['shard']
        pred = collected / ('result/jupyter_submission.jsonl' if mode == 'notebook' else 'submission.jsonl')
        raw_parts[mode, shard] = (pred, collected)
'''
    text = text[:start] + replacement + text[end:]
    text = replace_once(text, "release / 'qualification-v279/source/predict_notebook.ipynb'", "REPO / 'work/v27/v281/qualification/KEY/source/predict_notebook.ipynb'")
    text = replace_once(text, "REPO / 'outputs/public/v27.9-mon/15-g1d-c720.jsonl'", "REPO / records['scores']['file']")
    text = replace_once(text, 'from v28_parity_contract import p50_v28, timing_authority', 'from v28_parity_contract import p50_v28')
    start = text.index('    authority = timing_authority(timeouts, slow)')
    end = text.index('    report = {', start)
    text = text[:start] + '''    assert timeouts <= 1 and slow <= 70
    assert records['parity']['timing_ship_gate_authorized'] and records['parity']['timing_ship_gate_pass']
    assert records['parity']['timing_exception_user_approved'] is False
    evidence[str(traces_path.relative_to(REPO))] = sha(traces_path)
    assert records['scores']['sha256'] == sha(reference_path)
    assert records['scores']['public_score'] == intake['selected']['score'] >= 58.83
    assert intake['selected']['timeouts_at_50s'] <= 1 and intake['selected']['T4_over_27_5s'] <= 70
    assert records['source']['controller_commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
''' + text[end:]
    text = replace_once(text, "'timing_exception_user_approved': True", "'timing_exception_user_approved': False")
    text = replace_once(text, "'public_score': 58.33", "'public_score': records['scores']['public_score']")
    text = replace_once(text, "'58.33 is the retained user score of the exact-stack P50 reference; production30s output has no separate score.'", "'The reported public score belongs to the exact-stack P50 reference; production30s output has no separate score.'")
    text = text.replace('Monday final_llm selection remains separate.', 'The18:00 selected swap binding is independently verified; final handoff still requires its document check.')
    text = replace_once(text, "'final_llm_selected': False", "'final_selection_verified': True")
    text = text.replace('v27C-c720-full-parity-v28.json', 'v27C-c720-full-parity-v281.json')
    text = text.replace('KEY', key)
    text = transform(key, 'checker/c720-final-v28.py', text)
    ast.parse(text)
    target = HERE / 'swap-tools' / key / 'checker' / (key + '-final-v281.py')
    assert not target.exists()
    target.write_text(text)
    write(target.parent / (key + '-final-derivation.json'), {'time': now().isoformat(), 'candidate': key,
          'original_sha256': sha(path), 'output_sha256': sha(target), 'generator_sha256': sha(__file__),
          'runtime_change': False, 'C4_executed': False})
    print({'candidate': key, 'C4_checker_prepared': True, 'C4_executed': False})


if __name__ == '__main__':
    prepare(sys.argv[1])
