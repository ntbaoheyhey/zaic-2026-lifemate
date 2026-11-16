"""Measure production watchdog cleanup with synthetic stalled model callbacks."""
import json
import tempfile
import time
from pathlib import Path

from test_v22_release_runtime import TestEnvironment
from v22_release_runtime import ReleaseWatchdog


class Handler:
    def __init__(self, settings):
        pass

    def __call__(self, row, publish):
        env = self.sample_environment(row['id'], publish)
        if row['id'] != 'slow-asr':
            env.call('add', {'n': 1})
        if row['id'].startswith('slow'):
            time.sleep(40)
        return {'trace': {'stop_reason': 'complete'}}


if __name__ == '__main__':
    outcomes = []
    with tempfile.TemporaryDirectory() as temp:
        worker = ReleaseWatchdog(Handler, {}, TestEnvironment)
        try:
            for index, sid in enumerate(('slow-asr', 'following-asr', 'slow-llm', 'following-llm')):
                outcome = worker.run({'id': sid}, Path(temp) / str(index))
                elapsed = outcome['trace']['elapsed_seconds']
                assert elapsed <= 30, elapsed
                assert len(outcome['prediction']['tool_calls']) == (0 if sid == 'slow-asr' else 1)
                assert outcome['trace']['watchdog_fired'] == sid.startswith('slow')
                outcomes.append(outcome)
                print(json.dumps({'id': sid, 'seconds': elapsed}), flush=True)
        finally:
            worker.close(final=True)
    dest = Path('outputs/handoff/v22/v24B-deadline-cpu.json')
    dest.write_text(json.dumps({'scope': 'Synthetic model and environment; production watchdog; no GPU timing claim', 'outcomes': outcomes}, indent=2) + '\n')
