raise SystemExit('Superseded by v27.9 model-freeze correction; use V27-NOW and README-v279-A-next.md. Historical updater disabled.')
"""Record the checked lane-A takeover and prepared next operations."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
bus = root/'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
checker = bus/'C/v27C-S3-operations-v279.json'
assert load(checker)['verdict'] == 'GO' and not load(checker)['image_approved']
progress = {'time':stamp,'authority':'v27.9 top box and sections L/2/T',
            'lane':'A','stage':'OWNED_JOBS_LIVE_PREPARED_FINISHING_OPERATIONS_CHECKED',
            'source_commit':'f616445c4b17ac671406813d2f2d62c985e3b3f4',
            'operations_checker':str(checker.relative_to(root)),'operations_checker_sha256':sha(checker),
            'next_instructions':'work/v27/README-v279-A-next.md',
            'model_choice_deadline':'2026-11-16T12:00:00+07:00',
            'model_choice_latest':'2026-11-16T12:30:00+07:00',
            'hard_freeze':'2026-11-16T18:00:00+07:00',
            'raw_full_parity':'PENDING','VK2_done':False,'sealed':False,'uploadable':False}
path = bus/'B2A.json'
value = load(path)
value['s3_v279_progress'] = progress
path.write_text(json.dumps(value,indent=2)+'\n')
interface = bus/'A2LB.json'
request = load(interface) if interface.exists() else {}
request.update(time=stamp,lane='A',ownership_acknowledged=True,
    source='research/lifemate/codex-v27-single.md [v27.9] §2/§T',
    current_default={'job':'v26a-g1d-first-public-01','public_score':57.65,'weights':'G1d c360','source_commit':'f616445c4b17ac671406813d2f2d62c985e3b3f4','final_llm_selected':False},
    candidate_request={'deadline':'2026-11-16T12:00:00+07:00','latest':'2026-11-16T12:30:00+07:00','minimum_score':58.15,'timeouts50_max':1,'t4_slow_max':70,'required':'Checked LB2A exact file/weights/controller/config binding; pre-exported merge preferred. A starts a qualifying swap immediately.'},
    final_parity_file={'status':'NOT_READY','request_when':'After final sealed image C4 GO','instruction':'Lane B hands the final image P50 output as one Monday public file; A will provide exact path and hash after the final seal.'},
    account_loans={'status':'NONE','reason':'All twelve A accounts currently have RUNNING/QUEUED jobs; no transfer is granted.'})
interface.write_text(json.dumps(request,indent=2)+'\n')
now_path = bus/'V27-NOW.md'
old = now_path.read_text().splitlines()
old[0] = stamp+' v27.9 ACTIVE: lane A ship lane; choice Mon 12:00, freeze Mon 18:00; lane B owns public'
old = [line for line in old if not line.startswith(('S3 final operations:','Finishing operations:','Next instructions:'))]
index = next(i for i,line in enumerate(old) if line.startswith('| Account'))
old[index:index] = [
    'S3 final operations: seal-s3-v279.py --execute -> checker/s3-seal-v278.py -> build-s3-final-v279.py only after raw parity GO;18:00 guard checked. K5/K5b,CPU3,K2/K3,C4 remain.',
    'Finishing operations: six scripts prepared/compiled, separate preparation checker GO; missing-parity mutation test exit2 with unchanged context. Successful production paths unexecuted; no upload approval.',
    'Next instructions: work/v27/README-v279-A-next.md. A2LB acknowledges ownership/selection deadline; final_parity_file NOT_READY until final C4 GO.',
]
now_path.write_text('\n'.join(old)+'\n')
print(json.dumps({'time':stamp,'progress':progress['stage'],'checker':str(checker.relative_to(root)),'LB2A_present':(bus/'LB2A.json').exists(),'disk_free_gib':shutil.disk_usage(root).free/2**30,'uploadable':False}))
