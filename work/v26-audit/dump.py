import json,sys
P='work/v22/public50-cpu-shard0/public-input/data/public_test/public_test.jsonl'
T='outputs/kaggle/v25a-f4-0163eab2c0-both-01/collected/p0/public.traces.jsonl'
import glob
trainapps=set()
for f in ['outputs/cuda-latency-c1-04/data/train/train.jsonl']:
    for l in open(f):
        r=json.loads(l); trainapps|=set(r['context']['installed_apps'])
inp={json.loads(l)['id']:json.loads(l) for l in open(P)}
out=open('work/v26-audit/f4-p0-dump.txt','w')
stats={'n':0}
for l in open(T):
    r=json.loads(l); i=inp.get(r['id'])
    if not i: continue
    new=sorted(set(i['context']['installed_apps'])-trainapps)
    used=[]
    out.write(f"\n##### {r['id']} time={i['context']['current_time']} stop={r['stop_reason']} t={r['elapsed_seconds']:.1f}s newapps_installed={new}\n")
    for h in i['history']:
        if h['role']=='user': out.write(f"  H-user: {h.get('text') or h.get('audio')}\n")
        else: out.write(f"  H-asst: {h.get('text','')[:150]} calls={[c['name'] for c in h.get('tool_calls') or []]}\n")
    for s in r.get('asr_segments',[]): out.write(f"  ASR: {s['text']}\n")
    for e in r['trace']:
        if 'executed' in e:
            res=json.dumps(e.get('result'),ensure_ascii=False)
            out.write(f"  CALL {e['executed']['name']} {json.dumps(e['executed']['arguments'],ensure_ascii=False)}\n     -> {res[:260]}\n")
        elif e.get('final_text') or e.get('model_output'):
            mo=e.get('model_output','')
            if mo and '<tool_call>' not in mo: out.write(f"  FINAL: {mo[:200]}\n")
        if e.get('not_executed'): out.write(f"  NOTEXEC: {e.get('not_executed')}\n")
print(len(trainapps), sorted(trainapps))
