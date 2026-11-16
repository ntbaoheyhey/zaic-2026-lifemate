import json
import os
import subprocess
from pathlib import Path
from autopilot_state import append_experiment, atomic_write, locked, now, update_state

base = Path('outputs/v11-p/v11-p-main-mmrquota-gold152-01')
path = base.with_suffix('.score.json')
report = json.loads(path.read_text())
assert report['arm'] == 'main-mmr-quota' and report['mode'] == 'gold'
assert report['source_verified'] and report['scores']['candidate']['samples'] == 152
supervisor = json.loads(Path(str(base) + '-supervisor/run.json').read_text())
assert supervisor['status'] == 'complete' and supervisor['returncode'] == 0
score, control = report['scores']['candidate'], report['scores']['control']
delta, passed = report['paired']['delta_points'], report['gold_to_audio_pass']
assert passed == (delta >= 1)
job = 'v11-p-main-mmrquota-audio152-01' if passed else 'v11-p-main-reverse-gold152-01'
plan = 'outputs/v11-p/mmrquota-audio-supervised-plan-01.json' if passed else 'outputs/v11-p/reverse-gold-supervised-plan-01.json'
stamp = now()
event = {'id': base.name, 'session': 'P', 'time': stamp, 'partition': 'dev-A',
         'platform': 'Mac MLX4bit gold diagnostic60s',
         'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
         'decision': report['decision'], 'reason': 'Frozen complete152 gold delta>=1 gate',
         'scores': report['scores'], 'paired': report['paired'], 'evidence': str(path),
         'best_updated': False}
append_experiment('research/lifemate/experiments.jsonl', event)
finding = Path('research/lifemate/P-FINDINGS.jsonl')
with locked(finding):
    ids = [int(json.loads(line)['id'].split('-')[1]) for line in finding.read_text().splitlines()
           if json.loads(line)['id'].startswith('P11-')]
    number = max(ids) + 1
    entry = {'id': f'P11-{number:03d}', 'time': stamp,
             'claim': f"Terminal152 MMRquota gold {score['score']:.6f} vs{control['score']:.6f}, delta{delta:+.6f}, CI95{report['paired']['ci95']}; falseempty{score['false_empty']}vs{control['false_empty']}, timeouts{score['timeouts']}, errors{score['execution_errors']}. Frozen decision {report['decision']}; next{job}. No BEST/Kaggle change. R next runnableMac priority; Rchatgatewayerror requires fresh snapshot before any scheduling exception.",
             'evidence': str(path), 'status': 'confirmed'}
    with finding.open('a') as f:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')
        f.flush()
        os.fsync(f.fileno())
with locked('outputs/handoff/candidates.json'):
    p = Path('outputs/handoff/candidates.json')
    h = json.loads(p.read_text())
    v = h['P_v11']
    v.update(updated_at=stamp, status='MMR-gold-terminal-next-screen', mac_job=None,
             next_mac_owner='R',
             note=f'MMRgold {report["decision"]}; next P {job}. R next runnable turn; if verified inactive, P can use free lock for one screen then return Rpriority. Keep E5forR5.')
    v['mmr_main_gold'] = {'report': str(path), 'decision': report['decision'],
                          'paired': report['paired'], 'score': score['score'],
                          'control_score': control['score'],
                          'false_empty': score['false_empty'],
                          'control_false_empty': control['false_empty']}
    v['next_P_mac_request'] = {'job': job, 'plan': plan, 'status': 'ready-after-R-or-verified-inactive'}
    atomic_write(p, h)
def advance(state):
    state['next_step'] = f'Check current Ractivity and free shared lock, then {job}; preserve frozen gates and same-day provenance.'
    state['p2_v5']['phase'] = 'v11-MMR-gold-terminal'
    state['p2_v5']['mmr_main_gold_report'] = str(path)
    return state
update_state('outputs/autopilot-state.json', advance)
p = Path('research/lifemate/P-NOW.md')
s = p.read_text().splitlines()
s = [f'- MMR gold152 COMPLETE {stamp[11:16]}: delta{delta:+.4f}; {report["decision"]}; falseempty{score["false_empty"]}vs{control["false_empty"]} ({entry["id"]}).'
     if line.startswith('- MMR gold152:') else line for line in s]
s = [f'- Kiểm Ractivity/khóa rồi chạy {job}; R có lượt kế khi hoạtđộng, không bỏ qua cổng điểm.'
     if line.startswith('- Chấm MMR gold152 khi terminal;') else line for line in s]
s = [f'- MMR scorer COMPLETE; score: {path}; không chấm partial hoặc chạy lại.'
     if line.startswith('- MMR scorer waiter') else line for line in s]
assert len(s) <= 30
temporary = p.with_name('.P-NOW.tmp')
temporary.write_text('\n'.join(s) + '\n')
os.replace(temporary, p)
print(json.dumps({'finding': entry['id'], 'decision': report['decision'],
                  'score': score['score'], 'control': control['score'],
                  'paired': report['paired'], 'falseempty': [score['false_empty'], control['false_empty']],
                  'next': job}))
