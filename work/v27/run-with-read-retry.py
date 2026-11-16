"""Run an existing operation with bounded retries on explicit read-only SDK calls."""
import json
import runpy
import sys
import time
from pathlib import Path
from unittest.mock import Mock

from requests.exceptions import ConnectionError, Timeout

READS = frozenset({'IntrospectToken', 'GetKernelSessionStatus', 'GetKernel', 'GetDataset',
    'GetIamPolicy', 'ListKernels', 'ListKernelSessionOutput', 'GetAcceleratorQuota',
    'GetQuota', 'GetDatasetStatus', 'ListDatasetFiles'})


def retry_call(original, instance, service, method, request, response, *, budget, sleep=time.sleep):
    for attempt in range(4):
        try:
            return original(instance, service, method, request, response)
        except (ConnectionError, Timeout):
            delay = 2 ** attempt
            if method not in READS or attempt == 3 or budget[0] < delay:
                raise
            budget[0] -= delay
            print(json.dumps({'read_transport_retry': method, 'retry': attempt + 1,
                              'delay_seconds': delay}), flush=True)
            sleep(delay)


def smoke():
    fn = Mock(side_effect=[ConnectionError('fixture'), Timeout('fixture'), 'ok'])
    assert retry_call(fn, None, 'fixture', 'GetKernel', None, None,
                      budget=[20], sleep=lambda _: None) == 'ok'
    assert fn.call_count == 3
    for method, expected in [('PushKernel', 1), ('SetIamPolicy', 1), ('GetKernel', 4)]:
        fn = Mock(side_effect=ConnectionError('fixture'))
        try:
            retry_call(fn, None, 'fixture', method, None, None, budget=[20], sleep=lambda _: None)
            raise AssertionError('Expected transport failure')
        except ConnectionError:
            assert fn.call_count == expected
    print('READ_RETRY_SMOKE_PASS_MUTATIONS_NEVER_RETRIED')


if __name__ == '__main__':
    if sys.argv[1:] == ['--smoke']:
        smoke()
    else:
        from kagglesdk.kaggle_http_client import KaggleHttpClient
        original = KaggleHttpClient.call
        budget = [20]
        def call(self, service_name, request_name, request, response_type):
            return retry_call(original, self, service_name, request_name, request, response_type,
                              budget=budget)
        KaggleHttpClient.call = call
        target = Path(sys.argv[1]).resolve()
        repo = Path(__file__).resolve().parents[2]
        assert target.is_relative_to(repo) and target.suffix == '.py'
        sys.argv = [str(target), *sys.argv[2:]]
        sys.path.insert(0, str(target.parent))
        runpy.run_path(str(target), run_name='__main__')
