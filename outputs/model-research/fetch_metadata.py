import concurrent.futures,json,urllib.request,hashlib,math,struct
from pathlib import Path
ROOT=Path('outputs/model-research/evidence')
REPOS=['vinai/PhoWhisper-medium','vinai/PhoWhisper-large','openai/whisper-large-v3-turbo','Qwen/Qwen3-ASR-1.7B','khanhld/chunkformer-ctc-large-vie','nguyenvulebinh/wav2vec2-base-vietnamese-250h','nvidia/parakeet-ctc-0.6b-vi','Qwen/Qwen3.5-4B','Qwen/Qwen3-4B-Instruct-2507','Qwen/Qwen3-4B','Qwen/Qwen2.5-3B-Instruct','google/gemma-3-4b-it','google/gemma-3n-E4B-it','microsoft/Phi-4-mini-instruct','meta-llama/Llama-3.2-3B-Instruct','HuggingFaceTB/SmolLM3-3B','vinai/PhoGPT-4B-Chat']
def get(url, headers=None, cap=5000000):
 with urllib.request.urlopen(urllib.request.Request(url,headers=headers or {}),timeout=35) as r:
  b=r.read(cap+1)
  if len(b)>cap: raise ValueError('response too large')
  return b

def one(repo):
 d=ROOT/repo.replace('/','--');d.mkdir(exist_ok=True)
 try:
  info=json.loads(get('https://huggingface.co/api/models/'+repo+'?blobs=true'));(d/'api.json').write_text(json.dumps(info))
  rev=info['sha'];base='https://huggingface.co/'+repo+'/resolve/'+rev+'/'
  out={'repo':repo,'revision':rev,'createdAt':info.get('createdAt'),'lastModified':info.get('lastModified'),'license':info.get('cardData',{}).get('license'),'safetensors_api':info.get('safetensors'),'headers':[]}
  files=[x['rfilename'] for x in info.get('siblings',[])]
  for f in ['README.md','config.json','LICENSE','LICENSE.txt','chat_template.jinja','tokenizer_config.json']:
   if f in files:
    try:(d/f).write_bytes(get(base+f))
    except Exception as e:out[f+'_error']=str(e)
  for f in files:
   if f.endswith('.safetensors') and not f.startswith(('onnx/','onnx_')):
    try:
     # Read only header; close response immediately even when server ignores Range.
     with urllib.request.urlopen(urllib.request.Request(base+f,headers={'Range':'bytes=0-1048575'}),timeout=35) as r:
      prefix=r.read(8);n=struct.unpack('<Q',prefix)[0]
      if n>2000000:raise ValueError('unreasonable header')
      body=r.read(n)
     h=json.loads(body);count=sum(math.prod(v['shape']) for k,v in h.items() if k!='__metadata__')
     (d/(f.replace('/','_')+'.header.json')).write_bytes(body)
     out['headers'].append({'file':f,'count':count,'sha256':hashlib.sha256(body).hexdigest()})
    except Exception as e:out['headers'].append({'file':f,'error':str(e)})
  out['header_total']=sum(x.get('count',0) for x in out['headers']) or None
  (d/'audit.json').write_text(json.dumps(out,indent=2));return out
 except Exception as e:return {'repo':repo,'error':str(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
 for out in pool.map(one,REPOS):print(json.dumps(out),flush=True)
