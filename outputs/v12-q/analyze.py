"""Read existing artifacts only: no inference, ToolEnv replay, tokenizer, training, network."""
import sys,json,hashlib,statistics,math,re,collections,random,os
from pathlib import Path
sys.path[:0]=['src','scripts']
from lifemate.data import select_rows,tools_from_catalog
from diagnose_v10 import classify
ROOT=Path('../../../Downloads/train+public_test')
OUT=Path('outputs/v12-q')
hashes={}
def read(p):
 p=Path(p);b=p.read_bytes();hashes[str(p)]=hashlib.sha256(b).hexdigest()
 return json.loads(b)
def lines(p):
 p=Path(p);b=p.read_bytes();hashes[str(p)]=hashlib.sha256(b).hexdigest()
 return [json.loads(x) for x in b.splitlines() if x.strip()]
def metric(d):return d.get('score_with_recorded_timeouts',d['score'])
def detail(d):return {v['id']:v for v in d['details']}
rows=select_rows(ROOT,'train','outputs/dev-ab.json','dev-A');gold={r['id']:r['label']['tool_calls'] for r in rows}
catalog=tools_from_catalog(ROOT,'train')
old=read('outputs/v10-d/best-gold-diagnosis.json')
main=read('outputs/v10-d/main-gold-diagnosis.json')
oracle=read('outputs/v10-d/main-oracle-names-diagnosis-03.json')
r1=read('outputs/v11-r1-clf-gold152-02.metrics.json')
kg=read('outputs/v11-p/research44-kaggle-attribution-01.metrics.json')
mmrgold=read('outputs/v11-p/v11-p-main-mmrquota-gold152-01.score.details.json')['candidate']
R={}
def taxonomy(name,m,p):
 pred={x['id']:x['tool_calls'] for x in lines(p)}
 d=detail(m);groups=collections.defaultdict(list)
 for sid in gold:
  cat,sub=classify(pred[sid],gold[sid],d[sid],catalog)
  groups[cat].append((sid,metric(d[sid])))
 assert len(d)==152 and abs(100*statistics.mean(metric(x) for x in d.values())-metric(m))<1e-8
 R[name]={'score':metric(m),'groups':{k:{'n':len(v),'lost_points':100*sum(1-s for _,s in v)/152} for k,v in groups.items()},'timeout_overlap':collections.Counter(classify(pred[i],gold[i],d[i],catalog)[0] for i in d if d[i]['timed_out']),'timeouts':sum(x['timed_out'] for x in d.values()),'state_fail':sum(not x['state_match'] for x in d.values())}
 return d,pred
taxonomy('v10_base_gold',old['metrics'],old['predictions'])
dm,pm=taxonomy('main_gold',main['metrics'],main['predictions'])
taxonomy('mmr_gold',mmrgold,'outputs/v11-p/v11-p-main-mmrquota-gold152-01.jsonl')
d0,_=taxonomy('e5_kaggle_audio',kg['main-e5'],'outputs/kaggle/v11-p-retrieval-a152-01/results/paired-retrieval/audio152-main-e5.jsonl')
d1,_=taxonomy('mmr_kaggle_audio',kg['main-mmr-quota'],'outputs/kaggle/v11-p-retrieval-a152-01/results/paired-retrieval/audio152-main-mmr-quota.jsonl')
dr,pr=taxonomy('r1_gold',r1,'outputs/v11-r1-clf-gold152-02.jsonl')
do=detail(oracle['metrics'])
sel={x['id']:set(x['selected_tools']) for x in read('outputs/v11-r1-tool-filter-cpu-01/dev-a-gold-clf.json')}
tr={x['id']:x for x in lines('outputs/v11-r1-clf-gold152-02.traces.jsonl')}
assert all(sel[i]==set(tr[i]['tool_filter']['selected_tools']) for i in gold)
gs={i:set(c['name'] for c in g) for i,g in gold.items()}
covered=[i for i in gold if gs[i]<=sel[i]]
exact=[i for i in gold if gs[i]==sel[i]]
rescued=[i for i in gold if metric(do[i])>metric(dm[i])+1e-10]
def subset(ids):
 return {'n':len(ids),'r1_win':sum(metric(dr[i])>metric(dm[i])+1e-10 for i in ids),'r1_loss':sum(metric(dr[i])<metric(dm[i])-1e-10 for i in ids),'r1_tie':sum(abs(metric(dr[i])-metric(dm[i]))<1e-10 for i in ids),'categories':dict(collections.Counter(classify(pr[i],gold[i],dr[i],catalog)[0] for i in ids)),'r1_delta_contribution':100*sum(metric(dr[i])-metric(dm[i]) for i in ids)/152,'oracle_delta_contribution':100*sum(metric(do[i])-metric(dm[i]) for i in ids)/152}
r1out={'gold_tool_instances':sum(map(len,gs.values())),'covered_instances':sum(len(gs[i]&sel[i]) for i in gold),'selected_instances':sum(map(len,sel.values())),'mean_size':statistics.mean(map(len,sel.values())),'min_size':min(map(len,sel.values())),'max_size':max(map(len,sel.values())),'mean_extra_tools':statistics.mean(len(sel[i]-gs[i]) for i in gold),'exact_gold_sets':len(exact),'covered_all':subset(covered),'oracle_rescued':subset(rescued),'oracle_rescued_and_covered':subset([i for i in rescued if i in covered]),'covered_without_improvement':subset([i for i in covered if metric(dr[i])<=metric(dm[i])+1e-10]),'missing':subset([i for i in gold if i not in covered])}
diff=[metric(d1[i])-metric(d0[i]) for i in gold]
sd=statistics.stdev(diff);z=statistics.NormalDist();factor=z.inv_cdf(.975)+z.inv_cdf(.8)
def power(n):v=.02*math.sqrt(n)/sd;return z.cdf(v-z.inv_cdf(.975))+z.cdf(-v-z.inv_cdf(.975))
rng=random.Random(2026);boots=sorted(100*statistics.mean(rng.choices(diff,k=152)) for _ in range(10000))
noise={'paired_sd':sd,'paired_variance':sd**2,'delta_points':100*statistics.mean(diff),'delta_standard_error_points':100*sd/math.sqrt(152),'ci95_bootstrap':[boots[249],boots[9749]],'n_for_plus2_two_sided_alpha05_power80':math.ceil((factor*sd/.02)**2),'power_at_152':power(152),'power_at_302':power(302),'mde80_at_302_points':100*factor*sd/math.sqrt(302),'single_mmr_score_standard_error_points':100*statistics.stdev([metric(d1[i]) for i in gold])/math.sqrt(152),'wins':sum(x>1e-10 for x in diff),'losses':sum(x< -1e-10 for x in diff),'ties':sum(abs(x)<1e-10 for x in diff),'qualification':'Sampling uncertainty; not run-to-run variance. Normal approximation, independent paired sample units; exploratory selected contrast.'}
devfreq=collections.Counter(c['name'] for g in gold.values() for c in g)
def freqstats(freq):
 total=sum(freq.values());dt=sum(devfreq.values())
 return {'tool_count':len(freq),'calls':total,'dev_tools_missing':sorted(set(devfreq)-set(freq)),'total_variation_vs_dev':.5*sum(abs(freq[t]/total-devfreq[t]/dt) for t in set(freq)|set(devfreq)),'top5':freq.most_common(5)}
train=lines('outputs/kaggle/v6-ft-main-epoch-01/dataset/train.jsonl')
training={}
for name,cap in [('main',8072),('fast',6144)]:
 tt=[r for r in train if r['total_tokens']<=cap]
 freq=collections.Counter(n for r in tt for n in re.findall(r'<function=([^>\n]+)>',r['completion']))
 initial=[r for r in tt if r['step']==0]
 training[name]={'pairs':len(tt),'dropped':len(train)-len(tt),'sources':len({r['source_id'] for r in tt}),'terminal_pairs':sum(r['terminal'] for r in tt),'first_turn_pairs':len(initial),'no_call_first_turn_pairs':sum(r['terminal'] for r in initial),'source_no_call':len({r['source_id'] for r in initial if r['terminal']}),'completion_tokens':sum(r['completion_tokens'] for r in tt),'tools':freqstats(freq)}
training['dev']={'sources':len(gold),'no_call':sum(not g for g in gold.values()),'tools':freqstats(devfreq)}
held=set(read('outputs/v8-r-agent-heldout-150-01/manifest.json')['ids'])
traindata=select_rows(ROOT,'train','outputs/splits.json','train');trainids={r['id'] for r in traindata}
p4=read('outputs/p4-training-partition-01/manifest.json')
data={}
for name,path in [('r3','outputs/v11-r3-expanded-curated-01/trajectories.jsonl'),('r4','outputs/v11-r4-entities-grounded-cpu911-03/trajectories.jsonl')]:
 tt=lines(path);freq=collections.Counter(s['action']['name'] for r in tt for s in r['steps'])
 sources={r['source_id'] for r in tt}
 data[name]={'trajectories':len(tt),'sources':len(sources),'empty':sum(not r['steps'] for r in tt),'unique_sequences':len({json.dumps([s['action'] for s in r['steps']],sort_keys=True,ensure_ascii=False) for r in tt}),'tool_sequences':len({tuple(s['action']['name'] for s in r['steps']) for r in tt}),'tools':freqstats(freq),'heldout_overlap':len(sources&held),'dev_a_overlap':len(sources&set(gold)),'outside_train':len(sources-trainids),'source_multiplicity':dict(collections.Counter(collections.Counter(r['source_id'] for r in tt).values()))}
partition={'train':len(trainids),'dev_a':len(gold),'train_heldout':len(held),'heldout_inside_train':held<=trainids,'dev_heldout_overlap':len(set(gold)&held),'combined_eval_n':len(set(gold)|held),'main_sft_heldout_overlap':len({r['source_id'] for r in train}&held),'p4_manifest_keys':list(p4)}
out={'scope':'CPU read/count/statistics only; no model/ToolEnv/tokenizer/network','taxonomy':R,'r1':r1out,'noise':noise,'training':training,'r3r4':data,'partition':partition,'input_sha256':hashes}
p=OUT/'analysis.json';p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='input_sha256'},ensure_ascii=False,indent=2))
