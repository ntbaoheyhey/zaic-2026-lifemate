import json,os,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
from c_check_no_public_leak import scan
args=json.loads(Path('work/c-synth/c50-command.json').read_text())['args']
args[args.index('--output')+1]='work/c-synth/c50-r02'
args += ['--resume-from','work/c-synth/c50/checkpoint.jsonl']
detector=c.local_forbidden()
paths=[Path('scripts/c_synth_recipe_detail_guard.py'),Path('scripts/c_generate_synth.py'),Path('tests/test_c_synth_recipe_detail_guard.py'),*Path('work/c-synth/c50-banks').glob('*.yaml')]
checks=[{'path':str(p),'sha256':c.sha(p),'reason':c.leak_reason({'text':p.read_text()},detector)} for p in paths]
assert all(r['reason'] is None for r in checks),checks
strict=scan([Path('scripts/c_synth_recipe_detail_guard.py'),Path('work/c-synth/c50-generator-additions.py'),Path('tests/test_c_synth_recipe_detail_guard.py'),*Path('work/c-synth/c50-banks').glob('*.yaml')],detector[1],c.BASE/'C/analysis-public',detector[2],detector[3])
assert all(not (r['public_ids'] or r['exclusive_sixgrams'] or r['listening_note_violations']) for r in strict)
c.save(c.BASE/'C/c13-c50-code-banks-leak-r02.json',{'time':c.now(),'leak_check':'pass','full_file_checks':checks,'strict_new_code_and_data':strict})
c.save(Path('work/c-synth/c50-resume-command.json'),{'args':args,'nice':10,'retained_sources':31,'diagnosis':'Transit missing-amount phrasings saturated near-deduplication; add twenty independently authored variants with invented journey context, preserve validator and all retained rows.'})
os.execv(sys.executable,[sys.executable,*args])
