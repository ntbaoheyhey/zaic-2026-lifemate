import json,os
from pathlib import Path
from autopilot_state import atomic_write,locked,now
stamp=now();out=Path('outputs/v11-p/status-resume-20261105-1450.json');assert not out.exists()
report={'time':stamp,'role':'P','instructions':'research/lifemate/codex-v11-P.md','user_paused':False,'disk_gib':450,'MMR_audio':{'job':'v11-p-main-mmrquota-audio152-01','status':'running','pid':18110,'rows_at_1450':60,'supervisor':18109,'deadline':'2026-11-05T16:28:47+07:00','score_partial':False},'BEST':{'kaggle':27.404970760233912,'previous':22.73026315789474,'public':26.44,'validated_submission_samples':634},'R':{'thread':'01a1aaa0-d11b-7543-afe6-4e8c8b4ba01b','active_verified':True,'next_mac':True,'train_pairs':5935,'pilot_started':False,'generation_shards':3},'automation':'one P hourly ACTIVE, D/L and prior P automations PAUSED; unchanged','conditional_eta':'25-40min audio from14:50; if qualified Kaggle2-4h then ifretainedpublic1-3h; no guaranteed score gain','next':'Terminal MMRaudio score, then P3 only if fixed gates pass. R next Mac. Live account/source preflight in progress.'}
atomic_write(out,report)
finding=Path('research/lifemate/P-FINDINGS.jsonl')
with locked(finding):
 ids=[int(json.loads(l)['id'].split('-')[1]) for l in finding.read_text().splitlines() if json.loads(l)['id'].startswith('P11-')];fid=f'P11-{max(ids)+1:03}'
 with finding.open('a') as f:f.write(json.dumps({'id':fid,'time':stamp,'claim':'Resumed from authoritative v11P/NOW/INBOX/findings. MMRaudio live60/152 at14:50, no partialscore. BEST27.405/public26.44/634validated; Ractive with5935trainpairs and3generation shards, pilotnotstarted. One P hourlyACTIVE and prior/D/Lpaused verified. Answered user morning/status and conditionalETA; no duplicated jobs or newmodelgain. Disk450GiB. P3quota/source preflight ongoing, RnextMac preserved.','evidence':str(out),'status':'confirmed'},ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
p=Path('research/lifemate/P-NOW.md');s=p.read_text().replace('đĩa 451 GiB','đĩa 450 GiB');s=s.replace('- 5 archive P cũ',f'- P3 readiness đang kiểm quota/source/inventory; status đã báo14:50 ({fid}); 5 archive P cũ');assert len(s.splitlines())<=30
p.with_name('.P-NOW.tmp').write_text(s);os.replace(p.with_name('.P-NOW.tmp'),p)
print(fid)
