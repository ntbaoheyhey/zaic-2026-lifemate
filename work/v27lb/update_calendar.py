"""Apply the user's revised model freeze without changing lane A state."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
bus = ROOT / 'outputs/handoff/v22'
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
digest = hashlib.md5((ROOT / 'research/lifemate/codex-v27-B.md').read_bytes(), usedforsecurity=False).hexdigest()
path = bus / 'V27B-NOW.md'
lines = path.read_text().splitlines()
lines[0] = stamp + ' v27.9 lane B ACTIVE'
replacements = {
    'Authority:': f'Authority: current codex-v27-B.md MD5 {digest}; explicit follow-up applied. R0/B0 complete22:08.',
    'Choice Mon': 'MODEL FREEZE Mon16Nov18:00 VN; last candidate score17:30, prefer14:00. No noon cutoff. BEST57.65; swap>=58.15 plus exact binding and timing GO.',
    'B1 selection': 'B1 learning complete. New qualifying leaders -> LB2A immediately; export begins within30min; final LB2A at18:00. No new reported score; no proposal yet.',
    'B2 source-only': 'B2 export plans: G1d-final(acc1) and soupG1a/G1b(acc21) independently GO; weights UNPRODUCED. acc1 dependencies readable; acc21 dataset403 diagnosed. First launches after tonight scores, deadline23:30.',
    'B4 after': 'B4 after tonight scores: same-init G1d-first/c1440 and G1d/G1g; prefer score14:00, hard last17:30. No new training/data; narrow B-local helper extensions need tests/checker.',
    'A2LB.json absent': 'A2LB22:07 acknowledged: parity NOT_READY, loans NONE; its noon deadline superseded by user follow-up. Lend on request; all B accounts to A18:00-22:00.',
}
for i, line in enumerate(lines):
    for prefix, replacement in replacements.items():
        if line.startswith(prefix):
            lines[i] = replacement
            break
path.write_text('\n'.join(lines) + '\n')
print(json.dumps({'time': stamp, 'model_freeze': '2026-11-16T18:00:00+07:00',
                  'last_candidate_score': '2026-11-16T17:30:00+07:00', 'prompt_md5': digest}))
