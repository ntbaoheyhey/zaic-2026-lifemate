"""Record the v27.9 public budget reset without inventing submission reports."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
bus = ROOT / 'outputs/handoff/v22'
budget = bus / 'PUBLIC-BUDGET.md'
old = budget.read_text()
assert not old.startswith('Sun left '), 'Preserve an already initialized v27.9 budget'
prior = [line for line in old.splitlines() if line.startswith(('| 1 |', '| 2 |', '| 3 |'))]
readme = (ROOT / 'outputs/public/v27.9-nop-ngay/README.md').read_text()
rows = []
for line in readme.splitlines():
    cells = [part.strip() for part in line.split('|')]
    if len(cells) == 8 and cells[1].isdigit():
        rows.append((cells[2], cells[3], cells[4], cells[5], cells[6]))
assert len(rows) == 8
text = ['Sun left 12 / 12 | Mon left 20 / 20',
        '# v27.9 public budget (lane B)',
        'Reset authorized by the user at Sun21:47; earlier submissions are outside this remaining allocation.',
        'A slot is charged only on a user-reported score or confirmation of submission. Eight reviewer files already handed; no repeat handoff.',
        '| Time handed (VN) | File | SHA256 | Why | Score / submission |',
        '|---|---|---|---|---|']
for file, job, sha, identity, delta in rows:
    text.append(f'| Sun~21:55 reviewer | outputs/public/v27.9-nop-ngay/{file} | {sha} | {job}; identity to BEST {identity}; A152 {delta} | Awaiting user report; not charged |')
text += ['', 'Earlier scores retained for provenance (before the reset):',
         '| # | Reported VN | File | SHA256 | Why | Score |', '|---|---|---|---|---|---:|', *prior]
budget.write_text('\n'.join(text) + '\n')
with (bus / 'PUBLIC.md').open('a') as stream:
    stream.write('\n\n## [V27B] v27.9 takeover — 2026-11-15 22:09 VN\n'
                 'The eight reviewer files in outputs/public/v27.9-nop-ngay/ were already handed. '
                 'Their older delivery holds above are superseded by v27.9 section P; raw binding checker GO and kit validation remain required. '
                 'No new score or submission confirmation has been reported to lane B. BEST stays 57.65 G1d-first. '
                 'Sun remaining12/12; Mon20/20. Timing is a swap gate, not a public handoff gate.\n')
print('BUDGET_RESET_12_20_EIGHT_UNCONFIRMED')
