"""Count selected-soup production worker losses from exact raw logs and traces."""
import argparse
import json
from common import ROOT, HERE, load, sha, write, now

def audit(checker=False):
    target = ROOT/'outputs/handoff/v22/C/v27C-w2-s82-supplement-v281.json' if checker else HERE/'w2-s82-supplement.json'
    assert not target.exists(), 'Do not replay a completed observation'
    runs = []
    for shard in (0,1):
        job = f'v27b-s82-p30-p{shard}-01'
        out = ROOT/'outputs/kaggle'/job/'collected'
        review = load(ROOT/f'outputs/handoff/v22/C/v27C-{job}-raw-v281.json')
        assert review['verdict']=='GO' and review['separate_checker']
        collection = load(out/'collection.json')
        assert review['collection_sha256']==sha(out/'collection.json')
        paths = [out/'predict.log',out/'submission.traces.jsonl',out/'submission.run.json']
        for p in paths:
            assert collection['files_sha256'][p.name]==sha(p)
        traces = [json.loads(s) for s in paths[1].read_text().splitlines()]
        events = []
        for line in paths[0].read_text().splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event,dict):
                events.append(event)
        run = load(paths[2])
        assert run['watchdog_seconds']==30 and run['internal_seconds']==27
        assert len(traces)==317 and all(t['watchdog_seconds']==30 for t in traces)
        restarts = [e['worker_restart'] for e in events if 'worker_restart' in e]
        runs.append({'job':job,'samples':317,
            'hard_kills':sum(t.get('watchdog_fired') is True or t.get('stop_reason')=='hard_timeout' for t in traces),
            'worker_restarts':len(restarts),'restart_ordinals':restarts,
            'model_unavailable':sum(t.get('stop_reason')=='model_unavailable' for t in traces),
            'max_elapsed_seconds':max(t['elapsed_seconds'] for t in traces),
            'log_lines_read':len(paths[0].read_text().splitlines()),
            'raw_sha256':{str(p.relative_to(ROOT)):sha(p) for p in paths}})
    report = {'time':now().isoformat(),'verdict':'GO','candidate':'s82',
        'scope':'Two s82 production-budget runs; raw counts only, no image or timing-exception approval',
        'runs':runs,'samples':634,'hard_kills':sum(r['hard_kills'] for r in runs),
        'worker_restarts':sum(r['worker_restarts'] for r in runs),
        'source_changed':False,'separate_checker':checker,'producer_metrics_read':False}
    write(target,report)
    print(json.dumps({k:report[k] for k in ('verdict','samples','hard_kills','worker_restarts','separate_checker')}))

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checker',action='store_true')
    audit(parser.parse_args().checker)
