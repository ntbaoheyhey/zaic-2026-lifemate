from pathlib import Path
from datetime import datetime
import json

now = datetime.now().astimezone().isoformat()
urls = ['https://arxiv.org/html/2609.18680v1', 'https://arxiv.org/html/2608.05759v1']
decision = {'time': now, 'decision': 'Keep ASR2; no repeat visible-context pilot.', 'new_sources': urls, 'reason': 'Context gains are on EN/ZH homophones and suffer distractor harm; the existing tool/prior-transcript path failed local A152. No distinct repair or Vietnamese evidence.', 'new_model_runs': 0, 'new_gpu_hours': 0}
Path('work/v2010-contextual-asr/decision.json').write_text(json.dumps(decision, indent=2) + '\n')
sources = [
    {'id': 'v2010-asr-hearincontext-v1', 'title': 'HearInContext', 'url': urls[0], 'year': 2026, 'what it measured': 'Tables2/3/4: controlled EN/ZH homophones and context-source ablations', 'the number': 'Table2 Qwen0.6B implicit recall63.63ZH/66.11EN vs45.39/43.23 no context', 'how it transfers to us': 'Supports context mechanism, not Vietnamese transfer', 'counter-evidence': 'Table3 context-only tuning loses4.61/4.56 recall under unrelated history; local visible-context path already rejected.'},
    {'id': 'v2010-asr-biasing-comparison-v1', 'title': 'How to Recognize New Words', 'url': urls[1], 'year': 2026, 'what it measured': 'TableI: BWER/UWER/WER with true hints and distractors', 'the number': 'Qwen1.7B Yodas BWER24.52to48.32 for0to250distractors; Libri-clean WER2.29to3.44', 'how it transfers to us': 'Broad tool vocabularies can introduce irrelevant hints', 'counter-evidence': 'ASR2 and Vietnamese commands not evaluated; 1.7B exceeds combined parameter limit.'},
]
p = Path('outputs/handoff/v20/SOURCES.jsonl')
assert all(s['id'] not in p.read_text() for s in sources)
with p.open('a') as f:
    for source in sources:
        f.write(json.dumps(source) + '\n')
text = '''
## R-2.6 addendum — Context quality still blocks a new ASR pilot

[HearInContext v1](https://arxiv.org/html/2609.18680v1), Table2, reports Qwen0.6B implicit target recall63.63/66.11 on Chinese/English versus45.39/43.23 without context. These controlled homophone cases are not Vietnamese commands. Table3 is counter-evidence: the1.7B80/20/0 mixture loses4.61/4.56 recall points under unrelated history; Table4 assistant-only results are also for1.7B. No eligible ASR2 continuation is justified.

[How to Recognize New Words v1](https://arxiv.org/html/2608.05759v1), TableI, shows Qwen1.7B Yodas BWER24.52to48.32 when distractors grow0to250; Libri-clean WER rises2.29to3.44. Neither paper demonstrates a gain from our broad visible tool metadata. `visible_asr_context` already supplies tool names/descriptions/enums and prior recognized speech; reuse the existing V16-L3 rejection summarized above.

→ Does not change: ASR2, inference, G1/G3 gates. Close without repeating a screen, reading public inputs or loading a model. Evidence: `work/v2010-contextual-asr/decision.json`.
'''
with Path('outputs/handoff/v20/RESEARCH-V20.md').open('a') as f:
    f.write(text)
finding = {'id': 'v2010-contextual-asr-no-reopen', 'time': now, 'claim': 'Two new primary-source context studies support homophone/rare-word gains but show distractor sensitivity. Current code already implements the visible-tool/prior-speech path rejected by V16-L3; no distinct local repair or Vietnamese gain is established. Keep ASR2 with0new inference/GPU and preserve completed screens.', 'evidence': 'work/v2010-contextual-asr/decision.json', 'status': 'confirmed'}
with Path('research/lifemate/V20-FINDINGS.jsonl').open('a') as f:
    f.write(json.dumps(finding) + '\n')
with Path('outputs/handoff/v20/BOARD.md').open('a') as f:
    f.write('\nDECIDED v20.10: retain ASR2 after new context-quality evidence; the current visible-context interface already exists and its local rejection stands. No new model run or repeated screen. Evidence: work/v2010-contextual-asr/decision.json.\n')
p = Path('research/lifemate/V20-NOW.md')
lines = p.read_text().splitlines()
lines[5] = 'Next: research training-only demonstration transfer; collect S3 guard05:37VN before dependent launch.'
lines[-1] = 'Updated ' + now + '; I17 paired FAIL; ASR context research preserves prior rejection/ASR2.'
p.write_text('\n'.join(lines) + '\n')
print(json.dumps(decision))
