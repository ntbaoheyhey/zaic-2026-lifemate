import collections,hashlib,json,math,unicodedata
from pathlib import Path
from diagnose_v10 import selected
from lifemate.data import make_input
from l10_dynamic_fewshot import DynamicBank,terms
from autopilot_state import atomic_write,now
planpath=Path('research/lifemate/v11-p-research31-plan.json')
plan=json.loads(planpath.read_text())
old=json.loads(Path('research/lifemate/v11-p-research7-plan.json').read_text())
cache=Path(old['data']['cached_asr'])
assert hashlib.sha256(cache.read_bytes()).hexdigest()==old['data']['cached_asr_sha256']
transcripts=json.loads(cache.read_text())
rows=selected(Path('../../../Downloads/train+public_test'),'train-heldout')
bank=DynamicBank('outputs/e5-fewshot-bank-v4-02')
assert not {r['id'] for r in rows}&{r['id'] for r in bank.examples}
def fold(token):
 return ''.join(c for c in unicodedata.normalize('NFD',token) if not unicodedata.combining(c)).replace('đ','d')
def query(item):
 history=[x['text'] for x in item.get('history',[]) if x['role']=='user']
 return terms(' '.join([item['request']]*2+history[-2:]))
def folded(counter):
 result=collections.Counter()
 for t,n in counter.items(): result[fold(t)]+=n
 return result
vocab=set(bank.df)
buckets=collections.defaultdict(set)
for token in vocab:buckets[fold(token)].add(token)
details=[];totals=collections.Counter();weighted_before=0;weighted_after=0
for row in rows:
 if row['id'] not in old['data']['complete_asr_ids']:continue
 g=collections.Counter(query(make_input(row,'train')))
 a=collections.Counter(query(make_input(row,'train',transcripts)))
 missing=g-a;extra=a-g;fg,fa=folded(g),folded(a)
 folded_missing=fg-fa
 recoverable=sum(missing.values())-sum(folded_missing.values())
 assert recoverable>=0
 collisions=[(k,v) for k,v in buckets.items() if len(v)>1 and k in fg]
 overlap=sum((folded(missing)&folded(extra)).values())
 assert overlap==recoverable
 entry={'id':row['id'],'gold_query_tokens':sum(g.values()),'asr_query_tokens':sum(a.values()),'missing_exact':sum(missing.values()),'missing_folded':sum(folded_missing.values()),'accent_compatible_matches':recoverable,'exact_multiset_equal':g==a,'folded_multiset_equal':fg==fa,'gold_tokens_in_ambiguous_bank_buckets':sum(n for t,n in g.items() if len(buckets[fold(t)])>1)}
 details.append(entry)
 totals.update({k:v for k,v in entry.items() if isinstance(v,int)})
 totals['samples']+=1
 totals['samples_with_accent_compatible_matches']+=recoverable>0
 # IDF-weighted deficit recovery: distribute folded matching capacity by
 # exact missing-token count, no semantic attribution to individual words.
 capacities=folded(extra)
 byfold=collections.defaultdict(list)
 for t,n in missing.items():byfold[fold(t)].append((t,n))
 for key,group in byfold.items():
  count=sum(n for t,n in group)
  weight=sum(n*math.log(1+(len(bank.docs)-bank.df[t]+.5)/(bank.df[t]+.5)) for t,n in group)
  weighted_before+=weight
  weighted_after+=weight*(1-min(count,capacities[key])/count)
out=Path('outputs/v11-p/research31-accent-mismatch-01.json')
assert not out.exists() and totals['samples']==149
report={'time':now(),'plan':str(planpath),'plan_sha256':hashlib.sha256(planpath.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'cache_sha256':old['data']['cached_asr_sha256'],'partition':'train-heldout','samples':149,'model_loaded':False,'ToolEnv_created':False,'totals':totals,'accent_compatible_fraction_of_missing':totals['accent_compatible_matches']/max(1,totals['missing_exact']),'idf_deficit_before':weighted_before,'idf_deficit_after_fold':weighted_after,'bank_vocab':len(vocab),'folded_bank_vocab':len(buckets),'ambiguous_bank_buckets':sum(len(v)>1 for v in buckets.values()),'bank_tokens_in_ambiguous_buckets':sum(len(v) for v in buckets.values() if len(v)>1),'details':details,'limitation':'Bag-of-query-token potential matches, not aligned ASR errors or semantic corrections. NFD stripping and d-stroke folding are lossy, not Unicode equivalence. Older cachedASR platform; no currentASR2/model quality evidence. No automatic policy or new model arm.'}
atomic_write(out,report)
print(json.dumps({k:v for k,v in report.items() if k!='details'},ensure_ascii=False))
