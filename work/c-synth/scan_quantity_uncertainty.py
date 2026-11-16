import json,re,sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
WORDS={'số','lượng','bao','nhiêu','vài','mấy'}
def changes(row):
    changed=[]
    for index,turn in enumerate([row,*[t for t in row.get('history',[]) if t['role']=='user']]):
        text=turn['audio_text'];noisy=turn.get('audio_text_asr',text)
        old=Counter(re.findall(r'\w+',text.casefold()));new=Counter(re.findall(r'\w+',noisy.casefold()))
        delta={w:[old[w],new[w]] for w in WORDS if old[w]!=new[w]}
        if delta:changed.append({'turn':index,'changed_tokens':delta,'text':text,'noisy':noisy})
    return changed
if __name__=='__main__':
    handoff=json.loads((c.BASE/'C2A.json').read_text());excluded=set(handoff['synth_quality_exclusions']['row_ids']);flagged=[];current=[]
    for entry in handoff['synth_batches']:
        if entry['source']!='C':continue
        noisy={x['id'] for x in entry['row_sources'] if x['view']=='noisy' and x['split']=='train'}
        p=c.SYNTH/'accepted'/f"{entry['batch']}-sources.jsonl"
        for r in c.load_rows(p):
            rid=r['id']+':noisy'
            if rid in noisy and (delta:=changes(r)):flagged.append({'id':rid,'batch':entry['batch'],'already_excluded':rid in excluded,'changes':delta})
    for r in c.load_rows(Path('work/c-synth/c34-combined.jsonl')):
        if delta:=changes(r):current.append({'id':r['id'],'changes':delta})
    result={'time':c.now(),'rule':'Conservative exclusion where ASR changes the count of a quantity-uncertainty syllable (số/lượng/bao/nhiêu/vài/mấy). The C34 audit found an indefinite quantity becoming one item; original deliveries stay immutable.','prior_flagged':len(flagged),'new_exclusion_ids':sorted({x['id'] for x in flagged}-excluded),'prior_rows':flagged,'current_rows':current}
    c.save(c.BASE/'C/c13-quantity-uncertainty-review.json',result)
    print(json.dumps({'prior_flagged':len(flagged),'new_exclusions':len(result['new_exclusion_ids']),'per_batch':dict(Counter(x['batch'] for x in flagged)),'current':current,'prior_examples':flagged[:5]},ensure_ascii=False))
