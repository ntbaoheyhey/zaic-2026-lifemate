"""Wait for ARCH work without inspecting unfinished experiment outcomes."""
import datetime
import json
import os
import time
from pathlib import Path

bus=Path('outputs/handoff/v13')
initial=(bus/'INBOX-ARCH.md').read_text()
initial_new=[b for b in initial.split('\n## ') if b.startswith('[new]')]
last_hb=0
while True:
    now=datetime.datetime.now().astimezone()
    text=(bus/'INBOX-ARCH.md').read_text()
    new=[b for b in text.split('\n## ') if b.startswith('[new]') and b not in initial_new]
    states={}
    for ticket in ('T-005','T-007'):
        obj=json.loads((bus/'tickets'/f'{ticket}.json').read_text())
        states[ticket]=obj['stage']
    teacher=json.loads(Path('outputs/v13-eng/t005-pilot-01/run.json').read_text())
    if new or any(s!='running' for s in states.values()) or teacher['status']!='running':
        print(json.dumps({'time':now.isoformat(timespec='seconds'),'ticket_stages':states,
                          'teacher_status':teacher['status'],'new_headers':[b.splitlines()[0] for b in new]}),flush=True)
        break
    if time.monotonic()-last_hb>=240:
        lock=bus/'.lockdir'
        try:lock.mkdir()
        except FileExistsError:pass
        else:
            try:
                dest=bus/'heartbeat-ARCH.json';tmp=bus/'heartbeat-ARCH.wait-tmp'
                tmp.write_text(json.dumps({'time':now.isoformat(timespec='seconds'),
                    'current_ticket':'T005/T007 terminal waiting; T015 accepted; no partial outcomes inspected',
                    'next_check':(now+datetime.timedelta(minutes=5)).isoformat(timespec='seconds'),'state':'active'},indent=2)+'\n')
                os.replace(tmp,dest)
                last_hb=time.monotonic()
            finally:lock.rmdir()
    time.sleep(5)
