"""Collect/check exact terminal parity jobs once; never choose, launch or build."""
import json
import subprocess
import sys
import time
from common import ROOT, HERE, load, now
sys.path.insert(0, str(ROOT/'outputs/handoff/v22/A/g1/operations-source-v1'))
from v25_collect import authenticate
from submission_wait import select_jobs

TERMINAL = {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}

def action(status, directory_exists, collection_exists, review_exists):
    if review_exists:
        assert collection_exists, 'Raw verdict without a collection'
        return 'done'
    if collection_exists:
        return 'check'
    assert not directory_exists, 'Preserve partial collection; require diagnosis'
    return 'collect' if status in TERMINAL else 'wait'

def step(script, key, job, label):
    log = HERE/f'{job}-{label}-watch.log'
    with log.open('x') as stream:
        subprocess.run([sys.executable, str(HERE/script), key, job], cwd=ROOT,
                       stdout=stream, stderr=subprocess.STDOUT, check=True)

def main():
    registry = select_jobs(load(HERE/'parity-registry.json')['jobs'])
    claims = {c['job']:c for c in load(ROOT/'outputs/handoff/kaggle-claims.json')['claims']}
    for row in registry:
        claim = claims[row['job']]
        assert claim['session'] == 'V27' and claim['v281_parity'] and claim['notebook_version'] == 1
    clients = {}
    last = {}
    while True:
        rows = []
        for row in registry:
            job, key = row['job'], row['candidate']
            claim = claims[job]
            out = ROOT/'outputs/kaggle'/job/'collected'
            collection = out/'collection.json'
            review = ROOT/'outputs/handoff/v22/C'/f'v27C-{job}-raw-v281.json'
            if review.exists():
                assert collection.exists()
                status = load(collection)['remote_status']
            else:
                account = claim['account']
                if account not in clients:
                    clients[account] = authenticate(ROOT, account)
                status = str(clients[account].kernels_status(claim['kernel_slug']).status).split('.')[-1]
            todo = action(status, out.exists(), collection.exists(), review.exists())
            if status != last.get(job):
                print(json.dumps({'time':now().isoformat(),'job':job,'status':status}), flush=True)
                last[job] = status
            if todo == 'collect':
                step('collect_parity.py', key, job, 'collect')
                assert collection.exists()
                todo = 'check'
            if todo == 'check':
                step('check_parity_result.py', key, job, 'raw-check')
                assert review.exists()
                print(json.dumps({'time':now().isoformat(),'job':job,'raw_verdict':load(review)['verdict']}), flush=True)
            rows.append({'job':job,'account':claim['account'],'status':status,'time':now().isoformat(),
                         'collected':collection.exists(),'raw_reviewed':review.exists()})
        target = HERE/'status-parity-watch.json'
        temporary = target.with_suffix('.tmp')
        temporary.write_text(json.dumps(rows, indent=2)+'\n')
        temporary.replace(target)
        subprocess.run([sys.executable,str(HERE/'state.py')],cwd=ROOT,stdout=subprocess.DEVNULL,check=True)
        if all(r['raw_reviewed'] for r in rows):
            print(json.dumps({'time':now().isoformat(),'status':'ALL_15_TERMINAL_RAW_REVIEWED','selection_done':False}),flush=True)
            return
        time.sleep(40)

if __name__ == '__main__':
    main()
