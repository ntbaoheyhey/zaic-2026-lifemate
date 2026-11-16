import json, sys, time
from pathlib import Path
sys.path[:0] = [str(Path.cwd() / 'scripts'), str(Path.cwd() / 'tests')]
from submission_runtime import HardWatchdog, RecordedEnvironment
from test_submission_runtime import SyntheticEnv
class Stall:
    def __init__(self, settings): pass
    def __call__(self, row, publish):
        env = RecordedEnvironment(SyntheticEnv(), publish)
        env.call('synthetic.write', {'value': 'test'})
        time.sleep(45)
        raise AssertionError('Watchdog did not interrupt')
if __name__ == '__main__':
    directory = Path(__file__).parent
    watchdog = HardWatchdog(Stall, {})
    try:
        result = watchdog.run({'id': 'synthetic-watchdog-30'}, directory / 'watchdog-30s-artifacts')
        trace = result['trace']
        assert trace['watchdog_fired'] and trace['watchdog_seconds'] == 30
        assert 30 <= trace['elapsed_seconds'] < 31.5
        assert trace['actual_calls_complete'] and len(result['prediction']['tool_calls']) == 1
        assert watchdog.process is None
        report = {key:trace[key] for key in ['elapsed_seconds','watchdog_seconds','watchdog_kind','watchdog_fired','deadline_overrun_seconds','actual_calls_complete']}
        report.update(cpu_synthetic_only=True, cuda_measured=False, preserved_calls=1)
        (directory / 'watchdog-30s.json').write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps(report))
    finally:
        watchdog.close()
