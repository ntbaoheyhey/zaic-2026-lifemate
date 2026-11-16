"""Bounded routine watcher: collect/check one landed public file, then yield."""
import json
import subprocess
import sys
import time
from common import ROOT, HERE, job, load, now

sys.path.insert(0, str(ROOT / 'outputs/handoff/v22/A/g1/operations-source-v1'))
from v25_collect import authenticate


def run(label, args):
    path = HERE / (label + '.log')
    assert not path.exists(), 'Keep every failed or successful operation log; diagnose before retry'
    print(json.dumps({'time': now().isoformat(), 'operation': label, 'status': 'STARTING'}), flush=True)
    with path.open('x') as stream:
        subprocess.run([sys.executable, *args], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)


def main():
    observed = {}
    deadline = now().replace(hour=17, minute=30, second=0, microsecond=0)
    while now() < deadline:
        claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
        pending = []
        for key in ('s81', 's82', 's83'):
            name = job(key)
            delivery = ROOT / 'outputs/handoff/v22/C' / f'v27C-{name}-delivery-v281.json'
            if delivery.exists():
                continue
            claim = next(c for c in claims if c['job'] == name)
            api = authenticate(ROOT, claim['account'])
            status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
            if observed.get(key) != status:
                print(json.dumps({'time': now().isoformat(), 'candidate': key, 'status': status}), flush=True)
                observed[key] = status
            if status == 'COMPLETE':
                run(key + '-public-auto-collect', ['work/v27/v281/collect_public.py', name])
                run(key + '-public-auto-measure', ['work/v27/v281/measure.py', key])
                run(key + '-public-auto-check', ['work/v27/v281/measure.py', key, '--checker'])
                checked = load(delivery)
                assert checked['verdict'] == 'GO' and checked['separate_checker']
                if checked['delivery_verdict'] == 'GO':
                    run(key + '-public-auto-handoff', ['work/v27/v281/public_handoff.py', key])
                    run(key + '-public-auto-handoff-check', ['work/v27/v281/public_handoff.py', key, '--checker'])
                run(key + '-parity-auto-source', ['work/v27/v281/prepare_parity.py', key])
                run(key + '-parity-auto-source-check', ['work/v27/v281/check_parity_source.py', key])
                print(json.dumps({'time': now().isoformat(), 'candidate': key, 'status': 'READY_FOR_USER_AND_PARITY_ACCOUNTS',
                                  'delivery_verdict': checked['delivery_verdict']}), flush=True)
                return
            assert status in ('RUNNING', 'QUEUED'), 'Terminal failure requires full-log diagnosis; do not retry'
            pending.append(key)
        if not pending:
            print(json.dumps({'time': now().isoformat(), 'status': 'ALL_PUBLIC_COLLECTED'}), flush=True)
            return
        time.sleep(90)
    print(json.dumps({'time': now().isoformat(), 'status': '17:30_CUTOFF_REACHED'}), flush=True)


if __name__ == '__main__':
    main()
