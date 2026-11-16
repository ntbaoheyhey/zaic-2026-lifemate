"""Freeze independently tested generated-success readers and publish their scope."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
BUS = ROOT / 'outputs/handoff/v13'
NOW = datetime.now().astimezone().isoformat(timespec='seconds')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic(path, text):
    temporary = path.with_name(path.name + '.ARCH.tmp')
    temporary.write_text(text)
    os.replace(temporary, path)


report = json.loads((HERE/'report.json').read_text())
assert report['all_passed'] and len(report['positive_cases']) == 7 and len(report['refusals']) == 1442
files = ['construction_records.py', 'launcher_records.py', 'live_records.py', 'test_reader.py']
freeze = {'time': NOW, 'scope': 'Independent generated component success evidence',
          'reader_files': {name: sha(HERE/name) for name in files},
          'source_pins': report['source_pins'], 'report_sha256': sha(HERE/'report.json'),
          'entrypoint': 'live_records.inspect(report, raw, source_text, source_pins, cache_root, prior_creations, platform)',
          'runtime_platform': 'linux', 'positive_cases': 7, 'refusal_cases': 1442,
          'pending_integration_checks': ['Preconstruction absence', 'Pair cache identity and cross-child receipt transfer',
                                         'Partial construction creation retention and failure classification'],
          'launch_approved': False}
(HERE/'freeze.json').write_text(json.dumps(freeze,indent=2)+'\n')
(HERE/'README.md').write_text('''# Independent generated-record reader

The frozen entry point is `live_records.inspect`. Supply the generated component report and raw witness report from the same boundary. Bind the selected eight Triton source pins and driver.c text from the reviewed wheel. Supply the exact pair cache path and the independently checked earlier creation ledger. Kaggle uses `platform="linux"`.

The reader checks chronological call trees, typed signature and descriptor metadata, transformed constants, generated source text, compiler/cache/publication/load links, current hooks, live utility and launcher owners, native loaders, registry records and executable mappings. It reconstructs generated cache keys from the original source text retained in `make_launcher` return locals. Actual parent cache identity and journal/transfer hashes belong to the pair integration review.

Seven positive fixtures cover three actual child processes, utility-only state, registry absence, an observed active callback and a synthetic extended Linux device-number projection. All 1,442 finite malformed-record cases refuse. The source fixture uses artificial compiler, native exports/loading and GPU edges. Early absence and partial-construction failure paths have separate integration checks pending.

Initial local reader attempts exposed the descriptor wrapper's source-defined default metadata, unordered source-pin storage, omitted returned-constant comparison and Linux device-number high-bit handling. Corrected code passes every fixture. Attempts and logs remain in this directory.
''')
claim='Independent generated-success reader frozen with7positives and1442malformed-record refusals. It validates source-selected utility/launcher construction, typed metadata/constants, generated text/cache keys, live owners, registry and native mappings without importing candidate runtime code. Positives include3freshprocesses,utility-only,registry absence,active callback and an extended Linux-device projection. Source-native edges remain artificial. Early absence, pair-transfer/cache identity and partial-construction retention remain separate integration work. Evidence outputs/v13-arch/generated-reader-01/freeze.json.'
lock = BUS/'.lockdir'
for attempt in range(50):
    try:
        lock.mkdir()
        break
    except FileExistsError:
        time.sleep(0.1)
else:
    raise RuntimeError('Shared bus is busy')
try:
    for name in ('DECISIONS.md','INBOX-ENG.md'):
        p=BUS/name;prefix='[new] ' if name.startswith('INBOX') else ''
        atomic(p,p.read_text()+f'\n\n## {prefix}{NOW} — T048 independent generated-success reader\n{claim}\nUse the frozen live_records.inspect interface with platform linux for Kaggle. Original generated source text is already present in make_launcher return locals, so preserve raw journals. Retain failure reports separately from successful-component classification. ARCH is preparing the remaining partial-creation and pair integration checks.\n')
    p=BUS/'tickets/T-048.json';ticket=json.loads(p.read_text());ticket['independent_generated_reader']={'freeze':'outputs/v13-arch/generated-reader-01/freeze.json','sha256':sha(HERE/'freeze.json'),'scope':freeze['scope'],'positive_cases':7,'refusal_cases':1442};atomic(p,json.dumps(ticket,indent=2)+'\n')
    p=BUS/'PIPELINE-SPEC.md';s=p.read_text();start=s.index('T045 prepares utility construction');end=s.index(' | T034–T047;',start)
    s=s[:start]+('T045 CPU04 and T047 CPU01 are independently accepted. T047 verifies10pins,33tests,35extra refusals and3fresh-process cache routes. T046 policy has80independent tests and128boolean cases. T048 is approved for local CPU combination preparation. Its generated-success reader passes7positive and1442malformed cases. Exact combined package, failure/transfer integration, collector and GPU launch reviews remain pending.')+s[end:];s=s.replace('| T034–T047; S57–S102 |','| T034–T048; S57–S102 |');atomic(p,s)
    atomic(BUS/'heartbeat-ARCH.json',json.dumps({'time':NOW,'session':'ARCH','current_ticket':'T-048','next_check':'Partial-creation reader and combined CPU package review','state':'active'},indent=2)+'\n')
finally:
    lock.rmdir()
p=ROOT/'research/lifemate/ARCH-FINDINGS.jsonl';rows=[json.loads(line) for line in p.read_text().splitlines() if line.strip()];number=max(int(row['id'].split('-')[-1]) for row in rows)+1
with p.open('a') as stream:stream.write(json.dumps({'id':f'ARCH13-{number}','time':NOW,'claim':claim,'evidence':['outputs/v13-arch/generated-reader-01/freeze.json','outputs/v13-arch/generated-reader-01/report.json'],'status':'confirmed'})+'\n')
p=ROOT/'research/lifemate/ARCH-NOW.md';lines=p.read_text().splitlines();lines[1]=f'- ARCH worktree .worktrees/train on codex/lifemate-train, updated {NOW}, disk378GiB.';lines[4]='- Next validate partial-creation retention and pair transfer for T048, then independently review combined CPU package/collector before launch.';lines[5]='- T047KEEP10pins/33tests/35refusals/3processes; T048runningCPU; independent generated-success reader7positives/1442refusals frozen.';lines[-1]=lines[-1].replace('T048approvedCPU','T048runningCPU');atomic(p,'\n'.join(lines)+'\n')
p=ROOT/'docs/team/WORKSTREAMS.md';s=p.read_text();old="The next three tickets cover T045 utility construction, T047 generated launcher construction and their separately reviewed numerical combination. T045's profiling and shared-cache lifecycle is accepted. Both generated components require immutable CPU review.";new='T045 and T047 generated components are independently accepted. T048 now integrates them with T046 under a separate CPU ticket. The independent generated-success reader passes seven positive and 1,442 malformed-record cases. The next three tickets cover the exact T048 integration and numerical review, T014 sequence-mean readiness and training, and T027 paired training after its gates pass.';assert old in s;s=s.replace(old,new).replace('Status: T003 reproduces archived scores.','T003 reproduces archived scores.');atomic(p,s)
print(json.dumps({'time':NOW,'finding':number,'freeze_sha256':sha(HERE/'freeze.json'),'now_lines':len(lines)}))
