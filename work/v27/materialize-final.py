"""Seal final public and matched A152 plans only after independent checkpoint GO."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src')]
from v26a_public import prepare as prepare_public
from v27a_final_a152 import prepare as prepare_a152
from v26a_training_plan import sha
from lifemate.run_io import atomic_json


def materialize(arm):
    blueprint = repo / f'work/v27/final-wave/{arm}.json'
    bp = json.loads(blueprint.read_text())
    c_path = repo / f'outputs/handoff/v22/C/v27C-g1{arm}-final-checkpoint.json'
    check = json.loads(c_path.read_text())
    assert check['verdict'] == 'GO' and check['sources_seen'] == 2600
    assert check['blueprint_sha256'] == sha(blueprint)
    training = repo / bp['training_launch']
    assert sha(training / 'plan.local.json') == check['training_plan_sha256']
    assert sha(training.parent / 'collected/collection.json') == check['collection_sha256']
    public = repo / 'outputs/kaggle' / bp['public_job'] / 'launch'
    a152 = repo / 'outputs/kaggle' / bp['a152_job'] / 'launch'
    assert not public.exists() and not a152.exists(), 'Preserve existing preparation for diagnosis'
    p = prepare_public(repo=repo, source=repo / bp['source'], training_launch=training,
                       original_path=repo / bp['original_path'],
                       input_manifests=[repo / name for name in bp['input_manifests']], output=public)
    a = prepare_a152(repo, public, repo / bp['evaluation_plan'],
                     repo / bp['evaluation_asset'], a152, bp['matched_parent_job'])
    record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
              'status': 'SEALED_AWAIT_SEPARATE_PLAN_CHECKER', 'arm': bp['arm'],
              'checkpoint_GO_sha256': sha(c_path), 'public': p, 'a152': a,
              'new_GPU_jobs': 0, 'public_launch': str(public.relative_to(repo)),
              'a152_launch': str(a152.relative_to(repo)), 'script_sha256': sha(Path(__file__))}
    out = repo / f'work/v27/final-wave/{arm}-materialization.json'
    assert not out.exists()
    atomic_json(out, record)
    print(json.dumps(record))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arm', choices=list('abcdefg'))
    materialize(parser.parse_args().arm)
