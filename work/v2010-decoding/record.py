import datetime
import json
from pathlib import Path

now = datetime.datetime.now().astimezone().isoformat()
sources = [
    {
        "id": "v2010-cd-small-v1",
        "url": "https://arxiv.org/html/2609.23742v1",
        "time": now,
        "evidence": "Tables5-6:14tasks;Qwen3-4B validity100/100/100,content1.000/0.999/1.000 for native/Outlines/XGrammar",
        "limits": "BF16,not2507/T4;function choice and parameter presence,not multi-turn state accuracy",
        "decision": "Keep semantic training priority;no grammar GPU pilot",
    },
    {
        "id": "v2010-cd-abstention-v1",
        "url": "https://arxiv.org/html/2608.13959v1",
        "time": now,
        "evidence": "Table6:Qwen3-4B enum masking tool-selection+5.9English/+13.5Korean;abstention-8.8/+2.0points",
        "limits": "Routing without argument/state evaluation;gold tool first;not Vietnamese native multi-turn inference",
        "decision": "Preserve no-call/ASK;no inference change without local structural-failure evidence",
    },
]
path = Path('outputs/handoff/v20/SOURCES.jsonl')
old = path.read_text()
assert all(source['id'] not in old for source in sources)
with path.open('a') as stream:
    for source in sources:
        stream.write(json.dumps(source) + '\n')
report = {
    'time': now,
    'decision': 'KEEP_NATIVE_INFERENCE_NO_GRAMMAR_PILOT',
    'new_gpu_hours': 0,
    'new_inference': False,
    'old_results_recomputed': False,
    'sources': [source['id'] for source in sources],
    'existing_evidence': 'work/v208-resume-2019/f1-train-residual.json',
    'reason': 'New primary sources do not establish semantic state-match gain on the current native stack. Existing train-only residual diagnosis does not identify syntax as the bottleneck;I10 already addressed measured timeouts. No current local structural-error ceiling is asserted.',
    'next': 'Prioritize actual S3/I15/I17 outcomes and conditional I18;preserve fixed gates.',
}
Path('work/v2010-decoding/decision.json').write_text(json.dumps(report, indent=2) + '\n')
with Path('outputs/handoff/v20/RESEARCH-V20.md').open('a') as stream:
    stream.write('''
## R-2.4 addendum — Small-model constraint evidence,12November

Tables5-6 of [the small-model study](https://arxiv.org/html/2609.23742v1) give Qwen3-4B schema validity100percent under all three decoders and content1.000/0.999/1.000 for native/Outlines/XGrammar. Its14tasks and function-choice/parameter-presence metric do not test our multi-turn state accuracy. Table6 of [the abstention study](https://arxiv.org/html/2608.13959v1) separates enum masking from a changed stop condition:Qwen3-4B tool selection gains5.9English/13.5Korean points from masking,while abstention changes-8.8/+2.0. This is routing without argument/state scoring and all gold tools are first;it neither establishes nor excludes a Vietnamese gain. Preserve no-call,ASK and native framing if a future grammar is tested.

Reuse the existing F1 train-only residual diagnosis;do not repeat it or claim a current grammar-specific ceiling. It identified timeouts and wrong states,with completed generations ending normally. I10 already addresses the measured timeout mechanism. No new local evidence now justifies diverting a GPU from semantic training candidates.

→ Does not change:inference,G1/G3 recipes or gates. Close this literature follow-up with0GPU;prioritize S3/I15/I17 and conditional I18. Sources:v2010-cd-small-v1,v2010-cd-abstention-v1;receipt:work/v2010-decoding/decision.json.
''')
with Path('research/lifemate/V20-FINDINGS.jsonl').open('a') as stream:
    stream.write(json.dumps({
        'id': 'v2010-constrained-decoding-no-launch',
        'time': now,
        'claim': 'Two new primary-source small-model studies do not establish a native multi-turn state-match gain for grammar decoding;Qwen4B control is already structurally valid in14tasks,and routing gains coexist with abstention harm. Reuse existing F1 residual diagnosis;no new inference,frozen-data audit or GPU. Preserve semantic-training priority and current inference.',
        'status': 'confirmed',
        'evidence': 'work/v2010-decoding/decision.json',
    }) + '\n')
with Path('outputs/handoff/v20/BOARD.md').open('a') as stream:
    stream.write('\nDECIDED v20.10: keep native inference after new small-model constraint literature;no grammar pilot without a demonstrated local structural failure mechanism. Existing residual diagnosis reused,0GPU/no repeated audit. Prioritize running S3/I15/I17 and conditional I18. Evidence:work/v2010-decoding/decision.json.\n')
path = Path('research/lifemate/V20-NOW.md')
lines = path.read_text().splitlines()
lines[5] = 'Next: finish conditional I18 launch handoff and active-result collection commands;collect active jobs04:54VN;I18 GPU waits for S3 verdict.'
lines[-1] = 'Updated ' + now + ';I18 runtime merged;constraint literature closed without new GPU;active jobs verified04:39VN.'
path.write_text('\n'.join(lines) + '\n')
print(json.dumps(report))
