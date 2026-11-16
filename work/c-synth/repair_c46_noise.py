import copy,json,random,re,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
from c_generate_synth import safe_noise
from synthlib import write_rows
p=Path('work/c-synth/c46-main/sources.jsonl');rows=c.load_rows(p)
confusions=json.loads((c.PACK/'asr_confusions.json').read_text())
protected=('loại','khẩu','phần','bếp')
changed=[]
for r in rows:
 noisy=r.get('audio_text_asr')
 if not noisy:continue
 clean=re.findall(r'\w+',r['audio_text'].lower());heard=re.findall(r'\w+',noisy.lower())
 reasons=[w for w in protected if clean.count(w)!=heard.count(w)]
 if not reasons:continue
 original=copy.deepcopy(r);r.pop('audio_text_asr',None);r['meta'].pop('noise',None)
 kept=safe_noise(r,confusions,r['meta']['seed'])
 assert r['label']==original['label'] and r['environment']==original['environment'] and r['history']==original['history']
 changed.append({'id':r['id'],'protected_terms':reasons,'new_noisy_view':kept})
remaining=round(.4*len(rows))-sum('audio_text_asr' in r for r in rows)
added=[]
for r in random.Random(5600046).sample(rows,len(rows)):
 if remaining==0:break
 if 'audio_text_asr' not in r and safe_noise(r,confusions,r['meta']['seed']):
  remaining-=1;added.append(r['id'])
out=Path('work/c-synth/c46-repaired');out.mkdir(exist_ok=False)
write_rows(out/'sources.jsonl',rows)
report={'time':c.now(),'input_sha256':c.sha(p),'output_sha256':c.sha(out/'sources.jsonl'),'sources':len(rows),'noisy_sources':sum('audio_text_asr' in r for r in rows),'repaired_views':changed,'replacement_noisy_ids':added,'labels_environments_histories_unchanged':True}
c.save(out/'repair.json',report);print(json.dumps(report,ensure_ascii=False))
