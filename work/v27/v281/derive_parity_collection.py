"""Derive candidate-local collectors from the proven c720 raw evidence path."""
import ast
from common import ROOT, HERE, sha, write, now


def replace(raw, before, after):
    assert raw.count(before) == 1, (before, raw.count(before))
    return raw.replace(before, after)


def sources():
    return {'collect_parity.py': ROOT / 'work/v27/collect-c720-v28.py',
            'check_parity_result.py': ROOT / 'work/v27/checker/c720-qualification-v28.py'}


def derive():
    outputs = {}
    for output, path in sources().items():
        raw = path.read_text()
        raw = replace(raw, 'root = Path(__file__).resolve().parents[' + ('2' if output == 'collect_parity.py' else '3') + ']',
                      'from common import ROOT as root, HERE\nfrom parity_contract import registered, checked_plan, plan_check_path')
        raw = replace(raw, "parser.add_argument('job')\njob = parser.parse_args().job",
                      "parser.add_argument('candidate', choices=['s81','s82','s83'])\nparser.add_argument('job')\nargs = parser.parse_args()\nkey, job = args.candidate, args.job\nregistered(key, job)")
        start = raw.index('assert job in {')
        end = raw.index('\n', start)
        raw = raw[:start] + raw[end + 1:]
        if output == 'collect_parity.py':
            start = raw.index("review = load(root / ('outputs/handoff/v22/C/v27C-c720-rescue-plans-v28.json'")
            end = raw.index("assert sha(launch / 'plan.local.json')", start)
            raw = raw[:start] + "work, dest, prepared, plan, checked = checked_plan(key, job)\n" + raw[end:]
            raw = replace(raw, "current.update(status='done', collected_at=record['time'])",
                          "current.update(status='done' if status=='COMPLETE' else 'failed', collected_at=record['time'])")
        else:
            start = raw.index("work = root / 'outputs/release/v27-g1d-c720/qualification-v279'")
            end = raw.index("out = root / 'outputs/kaggle'", start)
            raw = raw[:start] + "work, dest, prepared, plan, checked = checked_plan(key, job)\nreview = load(work/'source-receipt.json')\n" + raw[end:]
            raw = replace(raw, "reference = root / 'outputs/public/v27.9-mon/15-g1d-c720.jsonl'\n    assert sha(reference) == '599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a'",
                          "public = load(root / ('outputs/handoff/v22/C/v27C-v27b-' + key + '-public-01-delivery-v281.json'))\n    assert public['verdict']=='GO' and public['separate_checker']\n    reference = root / public['file']\n    assert sha(reference) == public['sha256']")
            raw = replace(raw, "plan = load(launch / 'plan.local.json')\nresult =", "plan = load(launch / 'plan.local.json')\nwall = load(out / 'wall-result.json')\nassert wall['hard_wall_seconds']==plan['hard_wall_seconds'] and wall['physical_gpu_hour_cap']==plan['physical_gpu_hour_cap']\nresult =")
        raw = raw.replace("f'outputs/handoff/v22/C/v27C-{job}-launch-v279.json'", "f'outputs/handoff/v22/C/v27C-{job}-launch-v281.json'")
        if output == 'check_parity_result.py':
            raw = raw.replace("f'outputs/handoff/v22/C/v27C-{job}.json'", "f'outputs/handoff/v22/C/v27C-{job}-raw-v281.json'")
        ast.parse(raw); compile(raw, output, 'exec')
        assert 'c720' not in raw.lower() or output == 'collect_parity.py'  # Collector docstring only.
        outputs[output] = raw
    return outputs


if __name__ == '__main__':
    for name, raw in derive().items():
        with (HERE / name).open('x') as stream: stream.write(raw)
    write(HERE / 'parity-collection-derived.json', {
        'time': now().isoformat(), 'sources_sha256': {str(p.relative_to(ROOT)): sha(p) for p in sources().values()},
        'outputs_sha256': {n: sha(HERE / n) for n in derive()}, 'executed_GPU_or_collection': False})
    print('Prepared candidate-scoped collection and raw checker; no results collected')
