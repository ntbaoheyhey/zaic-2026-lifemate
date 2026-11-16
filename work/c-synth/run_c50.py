import json,os,sys
from pathlib import Path
args=['scripts/c_generate_synth.py','--batch','c50','--seed','6000000','--count','1200','--banks','work/c-synth/c50-banks','--output','work/c-synth/c50','--jobs','2','--recipe-detail-guard','--coverage-first','--coverage-target','850','--clarifications','--date-corrections','--list-exclusions','--richer-context','--secondary-clarification','--total-budget','--budget-availability','--joined-booking']
Path('work/c-synth/c50-command.json').write_text(json.dumps({'args':args,'nice':10},indent=2)+'\n')
assert json.loads(Path('outputs/handoff/v22/C/c13-c50-new-code-banks-leak.json').read_text())['leak_check']=='pass'
os.execv(sys.executable,[sys.executable,*args])
