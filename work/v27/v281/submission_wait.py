"""Honor the user's wait-for-all-running-submissions instruction before choice."""
from common import ROOT, HERE, load, sha

TERMINAL = {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}

def select_jobs(rows):
    jobs = [r for r in rows if r['candidate'] in ('s81','s82','s83')]
    assert len(jobs)==15 and len({r['job'] for r in jobs})==15
    assert all(sum(r['candidate']==key for r in jobs)==5 for key in ('s81','s82','s83'))
    return jobs

def check_terminal(job, collection, review, collection_pin):
    assert collection['job'] == review['job'] == job
    assert collection['remote_status'] in TERMINAL, 'Submission job is still running or queued'
    assert collection['notebook_version'] == 1
    assert review['separate_checker'] is True and review['verdict'] in ('GO','NO-GO')
    assert review['collection_sha256'] == collection_pin
    if review['verdict'] == 'GO':
        assert collection['remote_status'] == 'COMPLETE'
    return {'job':job,'remote_status':collection['remote_status'],'raw_verdict':review['verdict'],
            'submission_success':collection['remote_status']=='COMPLETE' and review['verdict']=='GO',
            'collection_sha256':collection_pin}

def require_all_terminal():
    instruction = HERE/'user-wait-submissions.json'
    authority = load(instruction)
    assert authority['clock_only_1800_freeze_superseded'] is True
    assert authority['score_timing_binding_and_shipping_gates_unchanged'] is True
    registry_path = HERE/'parity-registry.json'
    jobs = select_jobs(load(registry_path)['jobs'])
    rows=[]
    for row in jobs:
        job=row['job']
        collected=ROOT/'outputs/kaggle'/job/'collected'
        path=collected/'collection.json'
        reviewed=ROOT/'outputs/handoff/v22/C'/f'v27C-{job}-raw-v281.json'
        assert path.exists() and reviewed.exists(), f'Wait for terminal collection and separate raw review: {job}'
        collection=load(path)
        entry=check_terminal(job,collection,load(reviewed),sha(path))
        for rel,pin in collection['files_sha256'].items():
            raw=(collected/rel).resolve()
            assert raw.is_relative_to(collected.resolve()) and sha(raw)==pin
        entry.update(candidate=row['candidate'],raw_checker_sha256=sha(reviewed))
        rows.append(entry)
    return {'authority_sha256':sha(instruction),'registry_sha256':sha(registry_path),
            'all_registered_jobs_terminal_and_reviewed':True,'jobs':rows,
            'scope':'Wait prerequisite only; existing exact score, parity, timing and C4 gates remain.'}
