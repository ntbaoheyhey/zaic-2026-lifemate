from pathlib import Path
p=Path('work/v27/live-v28-M.py'); text=p.read_text()
text=text.replace("'work/v27/live-v28-M'", "'work/v27/live-v281-M'").replace("'work/v27/live-v28-M/latest.json'", "'work/v27/live-v281-M/latest.json'")
text=text.replace('v28 ACTIVE: single merged session (lanes A+B); final = c720 route; pause void','v28.1 ACTIVE: W4b public/export preparation; c720 PRE-BUILT CANDIDATE; select18:00')
text=text.replace('Reserve for preregistered c720 rescue only; no new candidate jobs','W4b public/export or landed-candidate parity; fresh full launch admission required')
text=text.replace('the two approved failed S1/S1b tar deletions are complete.','scoped prior cleanup complete; no additional deletion authorized.')
Path('work/v27/live-v281-M.py').write_text(text)
