import collections
import json
from pathlib import Path
from autopilot_state import atomic_write, now
from cuda_latency import digest
from lifemate.data import read_jsonl, make_input
from lifemate.native_agent import build_messages

base=Path('outputs/v11-p')
plan=Path('research/lifemate/v11-p-research41-plan.json')
score_path=base/'v11-p-main-mmrquota-audio152-01.score.json'
score=json.loads(score_path.read_text())
pred=Path(score['candidate'])
assert digest(pred)==score['prediction_sha256']['candidate']
assert digest(pred.with_suffix('.run.json'))==score['run_sha256']['candidate']
run=json.loads(pred.with_suffix('.run.json').read_text())
assert run['status']=='complete' and run['samples']==152
prior_path=base/'research38-mmr-audio-value-overlap-01.details.json'
prior=json.loads(prior_path.read_text())
assert digest(prior_path)==json.loads((base/'research40-time-equivalence-01.json').read_text())['details_sha256']
fields=[r for r in prior['records'] if r['hhmm'] is not None]
assert len(fields)==9
rows={r['id']:r for r in read_jsonl('../../../Downloads/train+public_test/train/train.jsonl')}
traces={r['id']:r for r in read_jsonl(pred.with_suffix('.traces.jsonl'))}
# Manual semantic review of the preregistered six sources; quotes checked below.
reviews={
 'train_0973':dict(cue='altered',gold_cue='tám giờ đem trả',asr_cue='tám giờ đêm trả',requirement='local-clock-and-daypart',note='ASR introduces a night-time marker where gold has the verb bring; predicted 20:00 is consistent with that changed cue, without proving causality.'),
 'train_0482':dict(cue='altered',gold_cue='đúng giờ trên lịch',asr_cue='đúng giờ chín rưỡi',requirement='copy-event-time-from-history',note='ASR changes referential schedule cue to a clock expression; predicted19:30 also differs from literal9:30, so not a pure demonstrated ASR cause.'),
 'train_0311':dict(cue='altered',gold_cue='trước lúc xe tới 15 phút',asr_cue='trước 6 giờ sáng tới, với 5 phút',requirement='chained-duration-subtraction',note='Final reminder offset corrupted; earlier45-minute ride cue survives and ride schedule13:45 was correct.'),
 'train_1521':dict(cue='preserved',gold_cue='trước buổi tọa đàm của ổng ba mươi phút',asr_cue='trước buổi tọa đàm của ông ba mươi phút',requirement='history-event-date-minus-duration',note='Temporal relation survives; entity transcription changes. History contains event31/10 20:00; incorrect alarm uses30/10 20:30 despite selecting correct article.'),
 'train_0843':dict(cue='preserved',gold_cue='chín giờ sáng thứ sáu tuần sau',asr_cue='9 giờ sáng thứ sáu tuần sau',requirement='relative-weekday',note='Clock and next-Friday cue survive; prediction usesSaturday17/10 versus goldFriday16/10.'),
 'train_0187':dict(cue='preserved',gold_cue='mai dời muộn thêm 45 phút',asr_cue='mai dời muộn thêm 45 phút',requirement='event-shift-and-dependent-alarm',note='Event title transcription changes but correctevent selected.45minute delay and onehour alarm offset survive. Event shifted60minutes; alarm follows wrong newstart minus1hour, propagating earlier error.')}
assert set(reviews)=={r['id'] for r in fields}
cases=[]
for sid,review in reviews.items():
 row=rows[sid]; trace=traces[sid]
 mapping={x['audio']:x['text'] for x in trace['asr_segments']}
 gold=build_messages(make_input(row,'train')); audio=build_messages(make_input(row,'train',mapping))
 assert review['gold_cue'] in gold[-1]['content'] and review['asr_cue'] in audio[-1]['content']
 gc=json.loads(gold[0]['content'].split('CURRENT CONTEXT:')[-1]); ac=json.loads(audio[0]['content'].split('CURRENT CONTEXT:')[-1])
 assert ac['current_time']==gc['current_time'] and ac['timezone']==gc['timezone']
 selected=[r for r in fields if r['id']==sid]
 first=min(r['generation_step'] for r in selected)
 cases.append({'id':sid,**review,'field_count':len(selected),'clock_preserved':True,'current_time':ac['current_time'],'timezone':ac['timezone'],'gold_final':gold[-1]['content'],'asr_final':audio[-1]['content'],'fields':selected,'prior_results':[{'step':e['step'],'tool':e['executed']['name'],'result':e['result']} for e in trace['trace'] if 'result' in e and e['step']<first]})
summary={'time':now(),'plan_sha256':digest(plan),'score_sha256':digest(score_path),'prior_sha256':digest(prior_path),'trace_sha256':digest(pred.with_suffix('.traces.jsonl')),'sources':len(cases),'fields':len(fields),'source_cues':dict(collections.Counter(c['cue'] for c in cases)),'field_cues':dict(collections.Counter(c['cue'] for c in cases for _ in range(c['field_count']))),'clock_preserved_sources':sum(c['clock_preserved'] for c in cases),'dependent_error_fields':1,'source':'outputs/v11-p/research41-source-verification-01.json','interpretation':'Temporal errors are mixed: 3 sources/3fields have altered ASR cues, while3sources/6fields retain temporal cues. A clock-formatting-only repair cannot cover them. One alarm error propagates an incorrect earlier event shift.','limitations':['Manual semantic review of6preselected sources; not full dataset rate or causal attribution.','Preserved temporal cue does not imply every entity/content word is correctly transcribed.','No model rerun, candidate, repair, threshold tuning or quality gain; data remains local.']}
out=base/'research41-temporal-cues-01.json';assert not out.exists() and not out.with_suffix('.details.json').exists()
atomic_write(out,summary);atomic_write(out.with_suffix('.details.json'),cases)
print(json.dumps(summary))
