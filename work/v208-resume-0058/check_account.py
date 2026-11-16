import datetime
import getpass
import json
import os
import stat
from pathlib import Path

from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

mapping = json.loads(Path('kaggle/accounts.local.json').read_text())
token = getpass.getpass('Kaggle token (hidden): ').strip()
matches = []
for alias, config in mapping.items():
    folder = Path(config).expanduser()
    if (folder / 'access_token').read_text().strip() == token:
        matches.append((alias, folder))
assert len(matches) == 1, 'Credential not uniquely registered; inspect without exposing it'
alias, folder = matches[0]
with KaggleClient(api_token=token) as client:
    req = IntrospectTokenRequest()
    req.token = token
    response = client.security.oauth_client.introspect_token(req)
    assert response.active, 'Credential inactive'
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = token
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi()
api.authenticate()
quota = api.quota_view().gpu_quota
report = {
    'time': datetime.datetime.now().astimezone().isoformat(),
    'account': alias,
    'exact_credential_match': True,
    'authenticated': True,
    'pool_count': len(mapping),
    'remaining_gpu_hours': (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds() / 3600,
    'reserved_gpu_hours': quota.time_reserved.total_seconds() / 3600,
    'credential_dir_mode': oct(stat.S_IMODE(folder.stat().st_mode)),
    'credential_mode': oct(stat.S_IMODE((folder / 'access_token').stat().st_mode)),
    'registration_repeated': False,
    'gpu_probe_repeated': False,
}
out = Path(__file__).parent / 'account.json'
out.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report), flush=True)
