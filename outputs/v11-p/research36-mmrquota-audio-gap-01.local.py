import collections,hashlib,json,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from autopilot_state import atomic_write,now
from lifemate.data import read_jsonl

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=Path('research/lifemate/v11-p-research36-plan.json');scores={};details={};traces={};pins={}
for mode in ['gold','audio']:
    path=Path(f'outputs/v11-p/v11-p-main-mmrquota-{mode}152-01.score.json')
    score=json.loads(path.read_text());scores[mode]=score;pins[mode]=sha(path)
    metrics=json.loads(path.with_suffix('.details.json').read_text())
    for arm in ['control','candidate']:
        pred=Path(score[arm]);runpath=pred.with_suffix('.run.json');run=json.loads(runpath.read_text())
        assert sha(pred)==score['prediction_sha256'][arm] and sha(runpath)==score['run_sha256'][arm]
        assert run['status']=='complete' and run['samples']==152
        details[(mode,arm)]={x['id']:x for x in metrics[arm]['details']}
        traces[(mode,arm)]={x['id']:x for x in read_jsonl(pred.with_suffix('.traces.jsonl'))}
ids=set(details[('gold','control')]);assert len(ids)==152 and all(set(x)==ids for x in [*details.values(),*traces.values()])
cases=[]
for sid in sorted(ids):
    value={f'{mode}_{arm}':details[(mode,arm)][sid]['score_with_recorded_timeouts'] for mode,arm in details}
    selection={}
    for mode,arm in traces:
        turns=traces[(mode,arm)][sid].get('fewshot',{}).get('turns',[])
        selection[(mode,arm)]=turns[0]['source_ids'] if turns else []
    gain={mode:value[f'{mode}_candidate']-value[f'{mode}_control'] for mode in scores}
    cases.append({'id':sid,'scores':value,'gold_advantage':gain['gold'],'audio_advantage':gain['audio'],
                  'advantage_change_points_contribution':100*(gain['audio']-gain['gold'])/152,
                  'mmrquota_selection_changed':selection[('gold','candidate')]!=selection[('audio','candidate')],
                  'control_selection_changed':selection[('gold','control')]!=selection[('audio','control')],
                  'mmrquota_gold_perfect_audio_not':value['gold_candidate']==1 and value['audio_candidate']<1,
                  'control_gold_perfect_audio_not':value['gold_control']==1 and value['audio_control']<1})
groups=collections.defaultdict(list)
for c in cases:groups[(c['mmrquota_selection_changed'],c['control_selection_changed'])].append(c)
summary=[]
for (a,b),cc in sorted(groups.items()):
    summary.append({'mmrquota_selection_changed':a,'control_selection_changed':b,'samples':len(cc),
                    'gold_advantage_points':100*sum(c['gold_advantage'] for c in cc)/152,
                    'audio_advantage_points':100*sum(c['audio_advantage'] for c in cc)/152,
                    'advantage_change_points':sum(c['advantage_change_points_contribution'] for c in cc),
                    'advantage_increased':sum(c['audio_advantage']>c['gold_advantage']+1e-10 for c in cc),
                    'advantage_decreased':sum(c['audio_advantage']<c['gold_advantage']-1e-10 for c in cc),
                    'mmrquota_gold_perfect_audio_not':sum(c['mmrquota_gold_perfect_audio_not'] for c in cc),
                    'control_gold_perfect_audio_not':sum(c['control_gold_perfect_audio_not'] for c in cc)})
change=scores['audio']['paired']['delta_points']-scores['gold']['paired']['delta_points']
assert abs(sum(g['advantage_change_points'] for g in summary)-change)<1e-9
report={'time':now(),'plan_sha256':sha(plan),'scores_sha256':pins,'samples':152,
        'gold_advantage_points':scores['gold']['paired']['delta_points'],
        'audio_advantage_points':scores['audio']['paired']['delta_points'],
        'advantage_change_points':change,'groups':summary,
        'limitations':['Grouped observational differences, not effects of changing retrieval. Audio changes the model input and can change truncation/selection jointly.','Scores are existing complete152 official local results; no new inference, ToolEnv or partial MMR score.','No new arm, rerun, threshold change or Kaggle qualification.']}
out=Path('outputs/v11-p/research36-mmrquota-audio-gap-01.json');assert not out.exists() and not out.with_suffix('.details.json').exists()
atomic_write(out,report);atomic_write(out.with_suffix('.details.json'),cases)
print(json.dumps({'change':change,'groups':summary}))
