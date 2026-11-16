import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

now = datetime.datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
w = Path('work/v20-granite-decision')
m = json.loads((w / 'micro-metadata.json').read_text())
decision = {
    'time': now,
    'decision': 'No Granite pilot before pending B evidence.',
    'granite20b': 'Table4:84.71 overall on2024BFCL;142K,QLoRAr8,3epochs,8A10080GB.',
    'granite40_micro': {
        'revision': m['sha'], 'parameters': m['safetensors']['total'],
        'release': '2025-10-02', 'licence': 'apache-2.0',
        'bfclv3_overall': 59.98, 'layers': '40attention',
        'protocol': 'JSON detector compatible;not full runtime validation',
    },
    'counter_evidence': 'No isolated multi-turn score or comparable T4 fitting evidence. Both small-model cards omit Vietnamese from12-language list;uncertainty,not proof of failure.',
    'dependency_scale': 'Existing dependency50 verdict retains50;no copy-scale.',
    'change': 'Close named Granite research question;no base,recipe,gate,ASR or B03 authorization change.',
}
(w / 'decision.json').write_text(json.dumps(decision, indent=2) + '\n')
section = '''

## R-2.1 addendum — Granite recipe and small-base evidence

**Decision: retain pending B recovery; no Granite pilot now.** The [Granite function-calling paper v1](https://arxiv.org/html/2407.00121v1), Table4, reports84.71 overall on the2024 BFCL1700-instance suite for20B. Section4.2 uses142K examples,QLoRA rank8/alpha32,LR5e-5,three epochs on8A10080GB. This supports multi-task supervision but neither establishes sub5B multi-turn quality nor two-T4 throughput.

The [official3.3-2B card](https://huggingface.co/ibm-granite/granite-3.3-2b-instruct) lists an April16,2025 Apache2 release;metadata counts2,533,539,840 parameters. Its tool marker is unsupported by our native detector. The [official4.0-Micro card](https://huggingface.co/ibm-granite/granite-4.0-micro), unnumbered BFCLv3 evaluation row, reports59.98 overall for Micro Dense,not an isolated multi-turn score. October2,2025 release,Apache2,3,402,836,480 parameters satisfy the LLM size constraint. Its pinned config contains40attention layers despite the hybrid class name. Its pinned template passes our JSON protocol detector,not full runtime validation. Both cards omit Vietnamese from their12-language support list;uncertainty,not proof of failure.

Counter-evidence: the [official4.0 repository](https://github.com/ibm-granite/granite-4.0-language-models) supplies usage and prompt documentation but no comparable LifeMate/T4 fitting measurement. Aggregate accuracy and smaller parameter count alone do not establish a>=5-point ceiling or runtime recovery. No weights downloaded.

→ Does not change:G1/G3 recipe,base,ASR,inference,gates or pending B03 exception. Closes:the named Granite primary-source question. Evidence:`work/v20-granite-decision/decision.json`.
'''
with Path('outputs/handoff/v20/RESEARCH-V20.md').open('a') as h:
    h.write(section)
sources = [
    ('r21-granite20b-v1', 'Granite Function Calling v1', 'https://arxiv.org/html/2407.00121v1', 2024, 'Table4;section4.2', '84.71overall;QLoRAr8,3epochs,142K', 'Multi-task coverage', '20B,8A100;not BFCLv3 multi-turn'),
    ('r21-granite33-card', 'Granite3.3-2B official card', 'https://huggingface.co/ibm-granite/granite-3.3-2b-instruct', 2025, 'Release,language list and metadata', '2533539840parameters;Apache2', 'Small-base eligibility', 'No Vietnamese/T4 evidence'),
    ('r21-granite40-card', 'Granite4.0-Micro official card and pinned config/template', 'https://huggingface.co/ibm-granite/granite-4.0-micro', 2025, 'Unnumbered BFCLv3 row;config/template', '59.98overall;3402836480parameters;40attention layers', 'Native JSON detector compatible', 'No isolated multi-turn,Vietnamese or T4 result'),
    ('r21-granite40-code', 'Granite4.0 official repository', 'https://github.com/ibm-granite/granite-4.0-language-models', 2025, 'Usage and prompt documentation', 'Four model variants', 'Separate architecture and model size', 'No comparable LifeMate/T4 measurement'),
]
with Path('outputs/handoff/v20/SOURCES.jsonl').open('a') as h:
    for sid, title, url, year, measured, number, transfer, counter in sources:
        h.write(json.dumps({'id':sid,'time':now,'title':title,'url':url,'year':year,'what it measured':measured,'the number':number,'how it transfers to us':transfer,'counter-evidence':counter,'decision':'No Granite pilot before pending B evidence;gates unchanged'}) + '\n')
finding = {'id':'v20-granite-base-decision','time':now,'claim':'Granite20B Table4overall84.71 is2024BFCL,not eligible small multi-turn evidence. Granite4Micro3.40283648B dense40attention layers,Apache2,October2025;JSON template detected,overallBFCLv3 59.98. Inspected sources do not establish Vietnamese/T4 quality or throughput. No pilot,weights download or base change. Existing dependency50 verdict retains50;no copy-scale.','evidence':'work/v20-granite-decision/decision.json','status':'confirmed'}
with Path('research/lifemate/V20-FINDINGS.jsonl').open('a') as h:
    h.write(json.dumps(finding) + '\n')
p = Path('research/lifemate/V20-NOW.md')
lines = p.read_text().splitlines()
lines[1] = 'GateG0A:TF38.12375%<95;rollout10.10101on99/100;INCOMPLETE;G1closed;B03awaits exception.'
lines[5] = 'Next: poll acc9 trajectory200 at05:08VN;collect once if terminal;verify106pins,then state/replay/no-extra-writes.'
lines[9] = 'Nothing runnable:1trajectorypending;2G0retriesexhausted/B03approval;3G2programdone/wordingclosed;4ASRclosed;5manifestsdone;6researchdecided.'
lines[-1] = 'Updated ' + now + ';Granite decision saved;wait in<=60s intervals;B03pending;G1/G3closed.'
p.write_text('\n'.join(lines) + '\n')
print('Granite decision and4sources saved;no new GPU job;nextcheck05:08VN')
