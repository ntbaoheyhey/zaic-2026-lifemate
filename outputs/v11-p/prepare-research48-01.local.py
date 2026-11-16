import json
from pathlib import Path
from autopilot_state import atomic_write, locked, now

source = {'url': 'https://aclanthology.org/2023.findings-emnlp.930/', 'pdf': 'https://aclanthology.org/2023.findings-emnlp.930.pdf', 'authors': 'Shivanshu Gupta, Matt Gardner, Sameer Singh', 'year': 2023, 'quote': 'We further extend BSR and many standard metrics to easily optimizable set-level metrics', 'location': 'Section5 equation6 and algorithm1', 'scope': 'Supports greedy marginal coverage over sets; reported gains are other NLP tasks, not Vietnamese tool-agent or latency evidence.'}
verification = {'time': now(), 'source': source, 'verified': ['Publisher metadata title/authors/year', 'PDF section5:sum over query aspects of maximum candidate contribution', 'Algorithm1 greedy marginal increase and reset current cover when saturated'], 'proposal': 'CPU-only unigram Set-BM25 over existing MMRquota pool, exact token-fitting and same caps; one frozen candidate, no dense encoder.'}
atomic_write('outputs/v11-p/research47-source-verification-01.json', verification)
with locked('research/lifemate/p-sources.jsonl'):
    with Path('research/lifemate/p-sources.jsonl').open('a') as f:
        f.write(json.dumps({'time': now(), 'action': 'primary_source_verified', 'query': 'Research47 coverage-based set selection', 'source': source, 'evidence': 'outputs/v11-p/research47-source-verification-01.json'}) + '\n')
plan = {
    'id': 'P11-Research48', 'time': now(),
    'question': 'Can greedy marginal query coverage select better demos inside the exact MMRquota pool under the same2048token/3demo limits?',
    'trigger': 'Research46 heldout78gold/90audio requirednames lost at final selection; bank/top32 smaller.',
    'source': source, 'timebox_minutes': 45,
    'candidate': 'Replace only final first-turn selection: use existing MMRQuotaBank candidate pool and tieorder; compute exact existing BM25 contribution per query term; sum max over selected demos. Greedily choose largest marginal coverage candidate that fits exact2048tokens/context; reset coverage only on nonpositive maximum as Algorithm1. Keep query requestx2,last2userhistory,tokenizer,all demos,quota,max3,min2,subsequent truncation unchanged. No labels used in selection.',
    'control': 'Current MMRQuotaBank+FewShotBackend, same runtime/tokenizer; all299 control sourceIDs must match frozen Research13.',
    'data': {'gold': 'train-heldout150', 'audio': 'same149 old cachedASR from Research33', 'source_family_exclusion': 'bank530 originaltrain disjoint150heldout', 'scope': 'No devA/public inputs in selection experiment'},
    'cpu_gate': {'gold_covered_names_strict_increase': True, 'audio_covered_names_strict_increase': True, 'gold_extra_names_no_increase': True, 'audio_extra_names_no_increase': True, 'gold_empty_demos_no_increase': True, 'audio_empty_demos_no_increase': True, 'gold_zero_coverage_nonempty_no_increase': True, 'audio_zero_coverage_nonempty_no_increase': True, 'gold_audio_demo_set_change_no_increase': True},
    'stop': 'Any CPUgate failure:reject this fixedcandidate,no sweep or followupagent. Ifpassed queuegold/audio with currentMMR matchedcontrol afterR/P5Docker; standardKaggleconfirmation beforeBEST.',
    'latency': 'Report selector and tokenization hostCPU distribution; not CUDA/A30. No newmodel loaded;2CPUthreads,nice19.',
    'status': 'preregistered-before-output',
}
p = Path('research/lifemate/v11-p-research48-plan.json')
assert not p.exists()
atomic_write(p, plan)
entries = [
    {'id': 'P11-188', 'time': now(), 'claim': 'Research47 primary Gupta/Gardner/Singh2023 source verified. Hypothesis: greedy set-level query coverage may improve finaldemo choice without extra model or biggerprompt; no LifeMate quality evidence.', 'evidence': 'outputs/v11-p/research47-source-verification-01.json', 'status': 'hypothesis'},
    {'id': 'P11-189', 'time': now(), 'claim': 'Preregister Research48 oneCPUcandidate: budget-feasible greedy Set-BM25 on unchanged MMRquota pool,matched299heldout controls,strictcoverage/exposure/empty/stabilitygates;reject anyfailedgate,no sweep. First inline preparation had literal-newline syntax error before execution; corrected standalone helper.', 'evidence': str(p), 'status': 'hypothesis'},
]
with locked('research/lifemate/P-FINDINGS.jsonl'):
    with Path('research/lifemate/P-FINDINGS.jsonl').open('a') as f:
        for entry in entries:
            f.write(json.dumps(entry) + '\n')
p = Path('research/lifemate/P-NOW.md')
s = p.read_text().replace('Research47: nguồn/chọn tập demo theo budget,CPU;chưa arm.', 'Research47 nguồnGupta2023 đãkiểm;Research48 CPU Set-BM25 matchedMMR299case đang làm;chưa model.')
p.write_text(s)
print('Preregistered Research48; no candidate output yet')
