from pathlib import Path
import datetime
import json

now = datetime.datetime.now().astimezone().isoformat()
w = Path('work/v20-r28')
w.mkdir(exist_ok=True)
decision = {
    'time': now,
    'decision': 'This can change G2 data: CPU50 observation-dependent cross-app actions with existing execution/hash/family/manual gates.',
    'hypothesis': 'Output-to-argument dependencies can improve state match; potential>=5 points is unmeasured.',
    'local_evidence': 'compose concatenates independent requests; existing read-ID/history/battery branches remain useful. No frozen-data census.',
    'pilot': 'g2-dependency50-01',
    'families': ['contacts-to-phone', 'contacts-to-sms', 'contacts-to-note', 'calculator-to-note', 'calculator-conditional-note'],
    'gpu_hours': 0,
    'pass_rule': 'Clean execution,replay hash,zero frozen-family collision,hash-selected manual>=18/20.',
    'scope': 'Invented train-app fixtures;native actions only;no public inputs.',
    'scale': 'No expansion before acceptance;total<=10000;preserve5095.',
}
(w/'decision.json').write_text(json.dumps(decision, indent=2)+'\n')
p = Path('outputs/handoff/v20/RESEARCH-V20.md')
t = p.read_text()
section = '''## R-2.8 — Observation-dependent cross-app supervision

**Decision: add a CPU-only 50-task G2-a pilot, retaining all existing acceptance rules.** Current `v20_program_tasks.compose` concatenates independently specified actions across disjoint apps. Existing same-app ID reads, history grounding and the battery branch remain useful. Source inspection does not measure the assembled corpus's dependency coverage; no frozen-data census is justified.

[Magnet v1](https://arxiv.org/html/2503.07826v1), Table4, reports BFCL multi-turn12.75 for its initial graph,29.25 with merge/insert and33.38 for full14B SFT. This supports output-to-input links and varied interaction structure, not a predicted4B gain. Counter-evidence: its7B SFT comparison is26.50 against Hammer23.50; the34K-trajectory recipe differs from our hardware and data. No dedicated official implementation was identified in the paper or targeted search; do not substitute an unofficial reproduction.

[ToolACE-MT v1](https://arxiv.org/html/2508.12685v1), Table1, compares equal8000-instance datasets on Llama3.1-8B: multi-turn31.38 with simulation versus40.25 with refinement/verification; removing verification yields32.50. Table2 is cautionary: end-to-end agent accuracy is only8.4 despite34.0 process accuracy. More complex traces do not guarantee state success. The [official2.5 model card](https://huggingface.co/Team-ACE/ToolACE-2.5-Llama-3.1-8B) associates the model with multiple ToolACE techniques and shows a different call format. It neither isolates this paper's checkpoint nor justifies replacing our eligible base or renderer.

**Pilot G2-dependency50, revised by R-1:** five families connect contacts to phone/SMS/notes and calculator outputs to notes, including both outcomes of a conditional write. Resolve later arguments from actual kit results, using invented fixtures and train-app schemas only. Preserve the existing executor, replay hash, family exclusions and hash-selected20-row manual audit>=18/20. Native action/observation supervision only; no latent plans or thinking tokens. CPU cap45minutes,GPU0h. Potential>=5 score points is a hypothesis; only G1/G3 can establish improvement. No expansion before the pilot passes; preserve5095 accepted tasks, G0 priority and the10000-task limit.

→ Changes: G2-a family design and one CPU pilot. Does not change: G0/G1 gates, G1 manifest, inference, ASR, BEST or GPU allocation.

'''
assert '## R-2.8 — Observation-dependent' not in t
t = t.replace('## Remaining research queue\n', section+'## Remaining research queue\n')
t = t.replace('R-2.8 additional high-ceiling ideas remains open.', 'R-2.8 now proceeds to the preregistered dependency pilot.')
p.write_text(t)
sources = [
    ('r28-magnet-v1', 'Magnet v1', 'https://arxiv.org/html/2503.07826v1', 'Table4;section4.1', '14B12.75/29.25/33.38;7B26.50 vs23.50', 'Different scale,34K traces;not LifeMate'),
    ('r28-toolacemt-v1', 'ToolACE-MT v1', 'https://arxiv.org/html/2508.12685v1', 'Tables1,2', '8B31.38 to40.25;agentEA8.4', 'Process gains leave low state success'),
    ('r28-toolace-card', 'Official ToolACE2.5 card', 'https://huggingface.co/Team-ACE/ToolACE-2.5-Llama-3.1-8B', 'Usage and cited techniques', '8B;multiple techniques', 'Different renderer;not isolated MT checkpoint'),
]
with Path('outputs/handoff/v20/SOURCES.jsonl').open('a') as f:
    for ident, title, url, measured, number, counter in sources:
        f.write(json.dumps({'id':ident, 'time':now, 'title':title, 'url':url, 'year':2025, 'what it measured':measured, 'the number':number, 'how it transfers to us':'Explicit dependency supervision', 'counter-evidence':counter, 'decision':'CPU50 pilot;existing gates unchanged'})+'\n')
finding = {'id':'v20-r28-dependency-direction', 'time':now, 'claim':'R-2.8 preregisters CPU50 cross-app observation-dependent tasks. compose concatenates independent requests;same-app ID/history/conditional patterns already exist. Primary sources support dependency supervision but do not predict4B gains;no frozen-data audit or GPU launch.', 'evidence':['outputs/handoff/v20/RESEARCH-V20.md', 'work/v20-r28/decision.json', 'scripts/v20_program_tasks.py'], 'status':'confirmed'}
with Path('research/lifemate/V20-FINDINGS.jsonl').open('a') as f:
    f.write(json.dumps(finding)+'\n')
p = Path('outputs/handoff/v20/BOARD.md')
t = p.read_text()
row = '| G2-dependency50 | Revised by R-1: observation-linked cross-app arguments; r28-magnet-v1/r28-toolacemt-v1; potential>=5 unmeasured | Existing execution/replay/family checks; manual>=18/20 | 0 | PREREGISTERED CPU50; five train-app families; no scale before pass |\n'
p.write_text(t.replace('| Track-A |', row+'| Track-A |'))
p = Path('research/lifemate/V20-NOW.md')
lines = p.read_text().splitlines()
lines[5] = 'Next: implement G2-dependency50 CPU pilot in train worktree; output g2-dependency50-01;check02:34 VN.'
lines[9] = 'R-2.8 preregistered CPU50 output-dependent data;retain ASR2 and fixed gates.'
lines[-1] = 'Updated '+now+';R-2.8 complete;two GPU claims;disk145GiB.'
p.write_text('\n'.join(lines)+'\n')
print(json.dumps({'memo':'R-2.8 recorded', 'pilot':'CPU50 preregistered', 'now_lines':len(lines)}))
