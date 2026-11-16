from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
r=Path.cwd(); p=r/'outputs/handoff/v22/V27-NOW.md'; old=p.read_text(); backup=r/'work/v27/V27-NOW-before-v281.md'
if not backup.exists(): backup.write_text(old)
authority=r/'research/lifemate/codex-v28-single.md'; pin=hashlib.md5(authority.read_bytes()).hexdigest()
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
p.write_text(f'''{now} v28.1 ACTIVE: W4b public+export launch preparation; one merged session; NO final selected before18:00.
Authority: research/lifemate/codex-v28-single.md MD5 {pin}; v28.1 box overrides old early-final/no-new-jobs/standby rules.
User correction sent14:05: c720 tar is PRE-BUILT CANDIDATE, NOT FINAL; optional Drive upload only, NO portal submission/test before18:00 selection.
Preserve c720 tar/image and all completed C4/handoff evidence; no repack/recheck/delete. Old final wording is superseded, including linked13:58hand-off docs.
Current leader c720 public58.33; file18 separately58.33000. Monday16/20remaining; Sunday0/12. Swap bar58.83 plus timing/binding gates.
NEXT: launch uniform soups[c720,c1080], [c720,final], [c720,c1080,c1440,final] plus optional[c360,c720,c1080,c1440,final] by15:00; each public+parallel weight export after fresh quota/inventory/claim checks.
Use tested .worktrees/lb launchers and scripts/v27a_soup.py; exact controller453ae9f1 recovery+datecap3/W-PLall5036e4/alpha1. Learn/test+separate checker for new paths. No helpers/browser; no training/per-ID tuning.
As each public lands: raw/binding/634validator/<98percent scored identity checker; hand file; launch five parity jobs even before score. Download weights/context only for one leader scoring>=58.83.
Last score17:30. At18:00 select c720 unless qualifying new leader; then selected swap route by21:30/hard22:00 else c720. Do not run freeze-c720-v28.py blindly or before18:00.
One15min heartbeat active in current chat. No idle standby/DONT_NOTIFY before18:00 while useful work, idle accounts and public slots remain. Frozen LB2A/A2LB/V27B-NOW stay unchanged.
C720 completed: P50 632exact+2permitted prefixes; P30 575exact+59verified prefixes/0unexplained; notebook317/317; explicit timing exception4timeouts/66slow. K1-K5/K5b/CPU3/K3twice/C4/handoffGO. No RTX5090 timing.
Candidate tar: outputs/release/v27-g1d-c720/final-build-v279/zac2026_lifemate_v27_c720.tar.gz;15758030348bytes;MD5 0e4c5ece0a4a1bda6d18b906c4d00ebb;SHA256 9b343b8ed9535d9c2958a4c63c0d2743e813b19b41f4d363a09a7cb63cdfe8af.
Disk>=80GiB always/>=95beforebuild/export/load; no further deletion approved. User upload/test/result not reported. Prior state preserved in work/v27/V27-NOW-before-v281.md.
Account table below is historical11:42 inventory, pending live refresh; prior no-launch restrictions are superseded byv28.1.

'''+old[old.index('| Account |'):].replace('Idle; rescues skipped at11:30; no further GPU job authorized','Refresh live quota/inventory for W4b launch'))
notice=r/'outputs/release/v27-g1d-c720/V28.1-CANDIDATE-NOT-FINAL.md'
notice.write_text('''# v28.1 correction — candidate only

The c720 archive is a pre-built, C4-approved candidate. It is NOT the selected final before the18:00 model decision. The earlier SUBMIT.md and13:58 final wording are superseded by the v28.1 box in research/lifemate/codex-v28-single.md.

The user may upload the unchanged archive to Drive in advance, but must NOT submit or run the portal Docker test yet. Today's one Docker test is reserved for the final selected image after18:00. No upload/test result has been reported.

All existing technical receipts, image, archive and hashes remain untouched. Candidate MD5:0e4c5ece0a4a1bda6d18b906c4d00ebb.
''')
print({'time':now,'authority_md5':pin,'state':'W4B_ACTIVE_C720_PREBUILT_NOT_FINAL'})
