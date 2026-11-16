"""Preserve c720 helpers and derive separate, narrowly named c1080 adapters."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = {
    'retained_plan_contract': 'retained1080_plan_contract',
    'prepare_retained_pair': 'prepare_retained1080_pair',
    'launch_retained_pair': 'launch_retained1080_pair',
    'retained_operations': 'retained1080_operations',
}


def main():
    for old, new in NAMES.items():
        target = HERE / (new + '.py')
        assert not target.exists(), 'Preserve the earlier generated source'
        source = (HERE / (old + '.py')).read_text()
        source = source.replace('c00000720', 'c00001080').replace('c720', 'c1080')
        source = re.sub(r'\b720\b', '1080', source)
        for before, after in NAMES.items():
            source = source.replace(before, after)
        if old == 'launch_retained_pair':
            expected = "ACCOUNTS = {'public': 'acc16', 'a152': 'acc17'}"
            assert source.count(expected) == 1
            source = source.replace(expected, "ACCOUNTS = {'public': 'acc20', 'a152': 'acc21'}")
        compile(source, str(target), 'exec')
        target.write_text(source)
    print(json.dumps({'created': list(NAMES.values()), 'GPU_started': False}))


if __name__ == '__main__':
    main()
