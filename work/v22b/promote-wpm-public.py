"""Record the user-reported public result and select its exact ASR export."""
import copy
import datetime
import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from autopilot_state import locked
from lifemate.run_io import atomic_json
from v22_results import append_results
from v22_release_build import selection
from v22_prepare import selected_asr

bus = Path('outputs/handoff/v22')
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
stamp = datetime.datetime.now().astimezone().isoformat()
public = load(bus / 'B-public-wpm.done')
assert public['epoch'] == 4 and public['kit_validation_exit'] == 0
assert sha(public['file']) == public['sha256']
export_path = Path('outputs/kaggle/v22b-asr-pair-01/collected/asr-eval/W-PM/export.json')
export = load(export_path)
config = load(bus / 'solution2-build.json')
assert export['files_sha256'] == config['models']['asr']['files_sha256']
claims = load('outputs/handoff/kaggle-claims.json')['claims']
source = next(c for c in claims if c['job'] == 'v22b-asr-pair-01')
paired = load('outputs/kaggle/v22b-asr-pair-01/collected/paired-score.json')
result = {**public, 'time': stamp, 'metric': 'public_score', 'value': 45.98,
          'public_score': 45.98, 'score_source': 'user_report_current_chat',
          'baseline_public': 35.50, 'public_gain': 10.48, 'promotion_threshold': 36.00,
          'decision': 'PROMOTE_W_PM_EPOCH4',
          'export_receipt_sha256': sha(export_path)}
result.pop('user_notified_at', None)
result.pop('reported_score_pending', None)
record = {**copy.deepcopy(config['models']['asr']), 'repo': export['repo'],
          'epoch': 4, 'cer': export['cer'], 'params': export['parameters_conservative'],
          'source_type': 'private_kernel_output', 'kernel_slug': source['kernel_slug'],
          'kaggle_slug': source['kernel_slug'], 'notebook_version': 1,
          'kernel_output_version': source['kernel_slug'] + '/1',
          'model_path': 'asr-eval/W-PM', 'source_job': source['job'],
          'training_run': 'v22b-asr-whisper-small-01',
          'metadata_path': str(export_path.parent), 'export_receipt': str(export_path),
          'export_receipt_sha256': sha(export_path),
          'sha256': export['files_sha256']['model.safetensors'],
          'a152_gain': paired['a152_gain'], 'a152_at_50': paired['a152_at_50']['value'],
          'public_score': 45.98, 'public_file': public['file'],
          'public_sha256': public['sha256'], 'selection': 'v22.3-B public >=36.00',
          'training_scope': 'ASR_TRAIN4502; ASR_DEV534 held out',
          'status': 'PUBLIC_SELECTED_INFERENCE_EXPORT', 'selected_at': stamp,
          'note': 'Exact epoch4 FP16 export measured on public; later epochs remain candidates.'}
record_path = bus / 'asr-final-wpm-epoch4.json'
if record_path.exists():
 record = load(record_path)
 assert record['files_sha256'] == export['files_sha256'] and record['public_score'] == 45.98
else:
 atomic_json(record_path, record)
selected_asr({}, {}, record_path, export_path.parent)
selection(config)
added = append_results(bus / 'RESULTS.jsonl', [result])
with locked(bus / 'B2A.json'):
 data = load(bus / 'B2A.json')
 data['asr_final'] = copy.deepcopy(record)
 data['asr_for_eval'] = copy.deepcopy(record)
 data['asr_record_path'] = str(record_path)
 data['updated'] = stamp
 data['status'] = 'W_PM_EPOCH4_PUBLIC_SELECTED_SOLUTION2_CANDIDATE'
 v = data['v22_3']
 v['status'] = 'PUBLIC_PROMOTED_TRAINING_CONTINUES'
 v['shipping_decision'] = 'PROMOTE W-PM epoch4: user-reported public45.98 >=36.00; +10.48 vs ASR2'
 v['public'].update(public_score=45.98, reported_score_pending=False,
                    score_reported_at=stamp, score_source='user_report_current_chat')
 v['public_promotion'] = result
 v['solution2_build']['selected_asr_record'] = str(record_path)
 v['solution2_build']['shipping_status'] = 'W-PM epoch4 selected; production qualification/build pending'
 v['running'] = [c for c in v['running'] if c['job'] in {
     x['job'] for x in claims if x.get('session') == 'V22B' and x['status'] in {'running','claimed'}}]
 data['asr_eval_contract'].update(kind='whisper', selected_asr_record=str(record_path),
      selection_time=stamp, current_asr='W-PM epoch4', batch_all_sample_clips=True)
 data['B3_result']['superseded_for_selection_by'] = 'v22.3-B public45.98; retain paired results as history'
 atomic_json(bus / 'B2A.json', data)
with locked(bus / 'solution2-build.json'):
 cfg = load(bus / 'solution2-build.json')
 cfg['shipping_status'] = 'W-PM epoch4 selected by public45.98; Solution2 production qualification/build pending'
 cfg['selected_asr_record'] = str(record_path)
 cfg['public_selection'] = {'score':45.98, 'threshold':36.00, 'file':public['file'],
                            'sha256':public['sha256'], 'epoch':4, 'source':'user_report_current_chat'}
 atomic_json(bus / 'solution2-build.json', cfg)
with locked(bus / 'PUBLIC.md'):
 path = bus / 'PUBLIC.md'
 marker = 'W-PM epoch4 public45.98'
 if marker not in path.read_text():
  with path.open('a') as stream:
   stream.write('\n## B user report ' + stamp + '\n\n' + marker +
     ': user-reported score for ' + public['file'] + '; SHA256=' + public['sha256'] +
     '. Gain +10.48 vs C2-c1178 alpha1 + ASR2 (35.50), exceeding the36.00 threshold. '
     'Promote the exact measured epoch4 export to asr_final/asr_for_eval and select it for Solution2. '
     'Later epochs await Saturday paired A152 and public. Sealed Solution1 remains unchanged.\n')
with locked(bus / 'B-NOW.md'):
 path = bus / 'B-NOW.md'; lines = path.read_text().splitlines()
 lines[2] = 'Public DONE: C2-c1178 alpha1+W-PM epoch4=45.98; +10.48 vs35.50; 634kit-valid/65empty/0timeouts.'
 lines[6] = 'Decision DONE: exact measured W-PM epoch4 is asr_final/asr_for_eval; Solution2 config selected; asr-final-wpm-epoch4.json for A.'
 lines[9] = 'Waiting on user: Solution1 upload only; no score wait; training and Saturday evaluation preparation continue.'
 lines[-1] = 'Updated: ' + stamp
 assert len(lines) <= 14
 path.write_text('\n'.join(lines) + '\n')
atomic_json(bus / 'B-public-wpm-promotion.done', result)
print(json.dumps({'promotion':'W-PM epoch4', 'public':45.98,'gain':10.48,
                  'results_added':added,'asr_record':str(record_path),
                  'metadata_contract':'PASS','solution2_selection':'PASS'}))
