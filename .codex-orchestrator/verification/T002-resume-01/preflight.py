import hashlib
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path('scripts').resolve()))
from autopilot_state import atomic_write, now
from launch_job import active, process_identity
from lifemate import cli
from lifemate.run_io import read_prefix

base = Path('.codex-orchestrator/verification/T002-resume-01')
state = json.loads((base / 'state-before.json').read_text())
plan = json.loads(Path('research/lifemate/e2n-experiment-plan.json').read_text())
meta = json.loads((base / 'run-before.json').read_text())
command = plan['commands']['full']
checks = {}
def check(name, value):
    checks[name] = bool(value)
    assert value, name

def sha(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

check('authorized', state['status'] == 'running' and state['user_paused'] is False)
check('stop_absent', not Path('.codex-orchestrator/STOP').exists())
check('branch', subprocess.check_output(['git','branch','--show-current'],text=True).strip() == 'codex/lifemate-autopilot')
check('no_recorded_model', not any(active(job) for job in state['running_jobs']))
old_job = state['pause']['interrupted_jobs'][0]
identities = {str(pid): process_identity(pid) for pid in [old_job['pid'],old_job['worker_pid']]}
check('old_pids_absent', all(x is None for x in identities.values()))
processes = subprocess.check_output(['ps','-axo','pid,ppid,lstart,command'],text=True)
(base/'processes-before.log').write_text(processes)
model_processes = [line for line in processes.splitlines() if any(word in line for word in ['scripts/launch_job.py','-m lifemate.cli infer','scripts/transcribe_training.py','scripts/train_lora.py']) and '/bin/zsh -' not in line]
check('no_unrecorded_model', not model_processes)
check('same_resume_command', command == old_job['cmd'] and '--resume' in command)
sources = {str(p): sha(p) for p in sorted(Path('src/lifemate').glob('*.py'))}
check('source_plan_identical', sources == plan['source_sha256'])
check('source_run_identical', {Path(k).name:v for k,v in sources.items()} == meta['source_sha256'])
check('all_data_hashes_identical', all(sha(path) == digest for path,digest in plan['data_sha256'].items()))
check('all_model_hashes_identical', all(sha(Path(meta['config']['model'])/name) == digest for name,digest in plan['model_sha256'].items()))
check('c1_run_unchanged', sha('outputs/e1-native-dev-a-gold-01.run.json') == plan['control_run_sha256'])
with patch.object(sys,'argv',['lifemate.cli',*command[3:]]), patch.object(cli,'run_inference') as intercepted:
    cli.main()
    intercepted.assert_called_once()
    args,rows,root,split_name,catalog,budget,transcripts,asr_path = intercepted.call_args.args
config = {k:v for k,v in vars(args).items() if k != 'resume'}
ids = [row['id'] for row in rows]
check('config_identical', config == meta['config'])
check('models_manifest_identical', budget == meta['models'])
check('dataset_identical', sha(root/split_name/f'{split_name}.jsonl') == meta['dataset_sha256'])
check('selection_identical', hashlib.sha256('\n'.join(ids).encode()).hexdigest() == meta['selection_sha256'])
check('manifest_identical', sha(args.manifest) == meta['manifest_sha256'])
check('gold_mode_identical', transcripts is None and asr_path is None and meta['transcripts_sha256'] is None and meta['mode'] == 'gold-transcript-train-diagnostic')
check('selected_152', len(ids) == meta['samples'] == 152 and len(set(ids)) == 152)
artifacts = {}
for suffix,prediction in [('jsonl',True),('traces.jsonl',False)]:
    path = Path('outputs/e2n-dev-a-gold-01.'+suffix)
    content = path.read_bytes()
    parsed = read_prefix(path,ids,prediction=prediction)
    check('paired_prefix_'+suffix, len(parsed) == len(content.splitlines()) == 87 and content.endswith(b'\n'))
    record = {'bytes':len(content),'sha256':sha(path),'complete_records':len(parsed),'incomplete_records':0}
    check('pause_bytes_'+suffix, record == state['pause']['partial_counts'][suffix])
    artifacts[str(path)] = record
fingerprint = hashlib.sha256(json.dumps({'cmd':[x for x in command if x != '--resume'],'source':sources},sort_keys=True).encode()).hexdigest()
check('reservation_fingerprint_identical', fingerprint == state['reserved_runs']['E2n-dev-A-gold-01']['fingerprint'])
check('budgets_preserved', state['dev_b_uses'] == 1 and state['validation_uses'] == 0 and state['p2_v3']['new_iterations'] == 2 and state['p2_v3']['consecutive_discards'] == 1)
smoke = json.loads(Path('research/lifemate/e2n-smoke-01.json').read_text())
check('existing_smoke_passed', smoke['samples'] == 10 and smoke['timeouts'] == smoke['execution_errors'] == smoke['backend_errors'] == 0)
report = {'id':'E2n-dev-A-gold-01-T002-resume-preflight','at':now(),'commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'checks':checks,'passed':all(checks.values()),'model_loaded':False,'quality_evaluated':False,'old_pid_identities':identities,'preserved_records':87,'remaining_records':65,'reservation_fingerprint':fingerprint,'artifacts_before':artifacts,'run_metadata_sha256_before':sha(base/'run-before.json'),'source_hashes':sources,'data_hashes':plan['data_sha256'],'model_hashes':plan['model_sha256'],'command':command,'orchestrator_queue_sha256':sha('.codex-orchestrator/queue.json')}
atomic_write(base/'preflight.json',report)
print(json.dumps({'passed':report['passed'],'checks':len(checks),'paired_records':87,'remaining':65,'fingerprint':fingerprint,'model_loaded':False}))
