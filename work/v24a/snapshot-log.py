import argparse,json,signal
from pathlib import Path
from kagglesdk import KaggleClient
from kagglesdk.kernels.types.kernels_api_service import ApiGetKernelSessionLogsStreamRequest
p=argparse.ArgumentParser();p.add_argument('job');a=p.parse_args()
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
claim=next(c for c in claims if c['job']==a.job)
assert claim['session'] in {'V23A', 'V24A'}
mapping=json.loads(Path('kaggle/accounts.local.json').read_text())
token=(Path(mapping[claim['account']]).expanduser()/'access_token').read_text().strip()
path=Path('work/v24a')/(a.job+'-live.log')
class SnapshotEnd(BaseException):
 pass
def timed_out(*unused):raise SnapshotEnd('bounded log snapshot')
signal.signal(signal.SIGALRM,timed_out);signal.alarm(15)
response=None
try:
 with KaggleClient(api_token=token) as client:
  req=ApiGetKernelSessionLogsStreamRequest();req.user_name,req.kernel_slug=claim['kernel_slug'].split('/');req.version_label='v1';req.wait_for_logs_url_seconds=1
  response=client.kernels.kernels_api_client.get_kernel_session_logs_stream(req)
  total=0
  with path.open('wb') as f:
   for chunk in response.iter_content(chunk_size=1024):
    if chunk:f.write(chunk);f.flush();total+=len(chunk)
    if total>=1024*1024:break
except SnapshotEnd:pass
finally:
 signal.alarm(0)
 if response is not None:response.close()
print(json.dumps({'job':a.job,'log_bytes':path.stat().st_size if path.exists() else 0}))
