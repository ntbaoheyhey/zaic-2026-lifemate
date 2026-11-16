import argparse,hashlib,json,os,time,unicodedata
from pathlib import Path
from model_research_asr import WhisperResearchASR
from audio_gap import asr_measurements
from asr_slot_audit import normalize_tokens
from lifemate.asr import audio_path,audio_references,edit_distance
from lifemate.data import read_jsonl,tools_from_catalog
from lifemate.run_io import atomic_json
p=argparse.ArgumentParser();p.add_argument('--model',required=True);a=p.parse_args()
root=Path(os.environ['LIFEMATE_DATA_ROOT']);model=Path(a.model);name=model.name
out=Path('outputs/handoff/v20/asr-screen')/name;out.mkdir(parents=True,exist_ok=True)
if (out/'report.json').exists():raise RuntimeError('Result exists; never rerun')
lock=Path('outputs/handoff/mac-model.lockdir');lock.mkdir();atomic_json(lock/'owner.json',{'session':'V20','pid':os.getpid(),'job':'asr-'+name,'started':time.time()})
try:
 ids=json.loads(Path('outputs/dev-ab.json').read_text())['partitions']['dev-A'];raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl')};rows=[raw[s] for s in ids]
 references={t['audio']:t['audio_text'] for r in rows for t in [*r['history'],r] if 'audio' in t and 'audio_text' in t}
 refs=sorted({ref for r in rows for ref in audio_references(r)});assert len(refs)==534
 old=read_jsonl(out/'segments.jsonl') if (out/'segments.jsonl').exists() else [];cache={r['audio']:r for r in old};assert len(cache)==len(old) and set(cache)<=set(refs)
 meta={'status':'running','model':a.model,'ids':ids,'unique_clips':534,'completed':len(cache),'backend':'MLX Whisper FP16','decode':'greedy,vi,max256,no-context','decision':'This can change Track-A: CER <=9.9 and slot retention no worse than ASR2.','model_files':{p.name:hashlib.file_digest(p.open('rb'),'sha256').hexdigest() for p in model.glob('*.safetensors')}};atomic_json(out/'run.json',meta)
 if name == 'Zipformer-30M-RNNT-6000h':
  import sentencepiece as spm
  import sherpa_onnx
  import soundfile as sf
  processor=spm.SentencePieceProcessor(model_file=str(model/'bpe.model'))
  tokens=model/'tokens.txt'
  tokens.write_text(''.join(f'{processor.id_to_piece(i)} {i}\n' for i in range(processor.get_piece_size())))
  recognizer=sherpa_onnx.OfflineRecognizer.from_transducer(
   encoder=str(model/'encoder-epoch-20-avg-10.onnx'),decoder=str(model/'decoder-epoch-20-avg-10.onnx'),
   joiner=str(model/'joiner-epoch-20-avg-10.onnx'),tokens=str(tokens),num_threads=4,model_type='zipformer2')
  class Backend:
   def transcribe(self,path):
    samples,sr=sf.read(path,dtype='float32')
    if samples.ndim>1:samples=samples.mean(axis=1)
    stream=recognizer.create_stream();stream.accept_waveform(sr,samples);recognizer.decode_stream(stream)
    return stream.result.text.strip()
  backend=Backend()
  meta['backend']='sherpa-onnx FP32 CPU';meta['decode']='greedy,vi,no-context'
  atomic_json(out/'run.json',meta)
 else:
  backend=WhisperResearchASR(model)
 with (out/'segments.jsonl').open('a') as stream:
  for ref in refs:
   if ref in cache:continue
   started=time.monotonic();text=backend.transcribe(audio_path(root,'train',ref));record={'audio':ref,'text':text,'elapsed_seconds':time.monotonic()-started};cache[ref]=record;stream.write(json.dumps(record,ensure_ascii=False)+'\n');stream.flush()
   if len(cache)%10==0:
    meta['completed']=len(cache);atomic_json(out/'run.json',meta);print(json.dumps({'model':name,'completed':len(cache),'total':534}),flush=True)
 traces=[{'id':r['id'],'asr_segments':[cache[x] for x in audio_references(r)]} for r in rows];measurements,_,_=asr_measurements(rows,traces,tools_from_catalog(root,'train'))
 errors=chars=normalized_errors=normalized_chars=0
 for ref in refs:
  gold=unicodedata.normalize('NFC',references[ref]);pred=unicodedata.normalize('NFC',cache[ref]['text']);errors+=edit_distance(gold,pred);chars+=len(gold)
  gold=' '.join(normalize_tokens(gold));pred=' '.join(normalize_tokens(pred));normalized_errors+=edit_distance(gold,pred);normalized_chars+=len(gold)
 cer=measurements['surface']['unique_audio']['cer'];slots=measurements['slots'];checks={'cer_at_most_9_9':cer<=.099,'name_retention_not_worse':slots['name-or-other-text']['asr_lost']<=9,'number_retention_not_worse':slots['number']['asr_lost']<=3}
 report={'model':a.model,'clips':534,'raw_nfc_cer':errors/chars,'baseline_comparable_cer':cer,'number_normalized_cer':normalized_errors/normalized_chars,'measurements':measurements,'gate_checks':checks,'passed':all(checks.values()),'audio_agent_score':None,'promotion':False};atomic_json(out/'report.json',report);atomic_json(out/'transcripts.json',traces);meta.update(status='complete',completed=534);atomic_json(out/'run.json',meta);print(json.dumps({'model':name,'cer':cer,'pass':report['passed']}),flush=True)
finally:
 owner=json.loads((lock/'owner.json').read_text())
 if owner.get('pid')==os.getpid():(lock/'owner.json').unlink();lock.rmdir()
