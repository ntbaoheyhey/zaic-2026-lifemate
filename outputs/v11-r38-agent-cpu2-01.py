"""Real ToolEnv/MMR/hardwatchdog CPU smoke; model outputs are synthetic."""
import json
from pathlib import Path
from types import SimpleNamespace

from p11_mmr_quota import MMRQuotaBank
from r11_asr_agent import GuardedASRSample, visible_row
from r11_rationalize import digest
from render_fewshot_training import verify_paths
from submission_runtime import HardWatchdog
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json, timestamp


class SyntheticBackend:
    context_limit=16384
    def __init__(self,model):
        from transformers import AutoTokenizer
        self.tokenizer=AutoTokenizer.from_pretrained(model,local_files_only=True)
        self.last_finish_reason='stop'
        self.count=0
    def start_sample(self):self.count=0
    def complete(self,messages,max_tokens,deadline,tools=None):
        self.count+=1
        if self.count>1:return ''
        for tool in tools:
            spec=tool['function']
            if not spec.get('parameters',{}).get('required'):
                return f'<tool_call>\n<function={spec["name"]}>\n</function>\n</tool_call>'
        return ''


class SyntheticSpeech:
    def __init__(self):self.model=self
    def transcribe(self,path,deadline=None):return 'Bật đèn phòng khách'
    def generate(self,*args,**kwargs):return SimpleNamespace(text='Mở đèn phòng khách')


class CPUSample(GuardedASRSample):
    def __init__(self,settings):
        self.root=Path(settings['root'])
        self.runtime=load_runtime(self.root,'train')
        self.catalog=tools_from_catalog(self.root,'train')
        self.initial_hashes=settings['initial_state_hashes']
        self.backend=SyntheticBackend(settings['model'])
        self.asr=SyntheticSpeech();self.seed_setter=lambda _:None
        self.config=dict(settings['config']);self.config['fewshot_bank']=MMRQuotaBank(settings['fewshot_bank'])
        self.pin=self.config['fewshot_bank'].pin


def main():
    out=Path('outputs/v11-r38-agent-cpu2-01');assert not out.exists();out.mkdir()
    plan=json.loads(Path('outputs/v11-r6-agent-train16-plan-01.json').read_text());verify_paths(plan['input_sha256'])
    rows={r['id']:r for r in read_jsonl(Path('data/train/train.jsonl'))}
    worker=HardWatchdog(CPUSample,plan['settings'],seconds=30,startup=60)
    results=[]
    try:
        for arm in plan['arms']:
            for i,sid in enumerate(plan['ids'][:2]):
                row={**visible_row(rows[sid]),'_arm':arm}
                result=worker.run(row,out/'attempts'/arm/str(i))
                trace,pred=result['trace'],result['prediction']
                assert not trace['execution_error'] and not trace['timed_out'],trace
                assert trace['executed_call_count']==len(pred['tool_calls'])>0
                assert [t['executed'] for t in trace['trace'] if 'executed' in t]==pred['tool_calls']
                assert trace['watchdog_seconds']==30 and trace['watchdog_kind']=='spawn-process-sigkill'
                assert trace['retrieval_pin']['v11_policy']=='mmr_quota'
                assert trace['r6_asr_alternative']['enabled']==(arm=='alternative')
                assert len(trace['asr_segments'])>=1
                results.append({'arm':arm,'id':sid,'actual_calls':len(pred['tool_calls']),'hash_present':bool(pred['state_hash']),'history_and_current_asr_segments':len(trace['asr_segments']),'watchdog_seconds':30})
    finally:worker.close()
    record={'time':timestamp(),'status':'PASS','samples':2,'arms':2,'actual_calls':sum(r['actual_calls'] for r in results),'results':results,'models_loaded':False,'synthetic_asr_llm':True,'scope':'CPU integration only; realToolEnv/MMR/tokenizer/hardwatchdog,not agent or ASR quality','input_sha256':{'outputs/v11-r6-agent-train16-plan-01.json':digest('outputs/v11-r6-agent-train16-plan-01.json'),'outputs/v11-r38-agent-cpu2-01.py':digest('outputs/v11-r38-agent-cpu2-01.py')}}
    atomic_json(out/'report.json',record);print(json.dumps(record))


if __name__=='__main__':main()
