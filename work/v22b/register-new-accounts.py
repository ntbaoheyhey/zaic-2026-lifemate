"""Register user-supplied tokens privately; deduplicate token and live identity."""
import concurrent.futures
import datetime
import getpass
import json
import os
import re
import stat
import sys
from pathlib import Path

from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

ROOT = Path('/Users/bao/Documents/ChatGPT/zaic')
sys.path.insert(0, str(ROOT / '.worktrees/ship/scripts'))
from kaggle_claims import edit_claims


def identity(token):
    with KaggleClient(api_token=token) as client:
        request = IntrospectTokenRequest()
        request.token = token
        result = client.security.oauth_client.introspect_token(request)
        if not result.active or not result.username:
            raise ValueError('Inactive credential')
        return result.username.casefold()


def atomic_private(path, value):
    temporary = path.with_name(path.name + '.register-tmp')
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        stream.write(json.dumps(value, indent=2) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def main():
    raw = getpass.getpass('Kaggle tokens (hidden, one line): ')
    tokens = re.findall(r'KGAT_[0-9a-f]{32}', raw)
    if re.sub(r'KGAT_[0-9a-f]{32}|[\s\\,]+', '', raw):
        raise ValueError('Unexpected non-token input')
    unique = list(dict.fromkeys(tokens))
    assert unique
    paths = [ROOT / 'kaggle/accounts.local.json']
    paths += [p / 'kaggle/accounts.local.json' for p in (ROOT / '.worktrees').iterdir()
              if (p / 'kaggle/accounts.local.json').exists()]
    original = json.loads(paths[0].read_text())
    for path in paths:
        assert json.loads(path.read_text()) == original, 'Account maps differ before registration'
    old_tokens = {a: (Path(p).expanduser() / 'access_token').read_text().strip()
                  for a, p in original.items()}
    all_tokens = list(dict.fromkeys([*old_tokens.values(), *unique]))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        identities = dict(zip(all_tokens, pool.map(identity, all_tokens)))
    by_identity = {}
    for account, token in old_tokens.items():
        name = identities[token]
        assert name not in by_identity, 'Existing account pool has an identity duplicate'
        by_identity[name] = account
    registered, duplicates = [], []
    mapping = dict(original)
    now = datetime.datetime.now().astimezone().isoformat()
    with edit_claims(ROOT / 'outputs/handoff/kaggle-claims.json',
                     handoff=ROOT / 'outputs/handoff/v22/B-NOW.md'):
        for path in paths:
            assert json.loads(path.read_text()) == original, 'Concurrent account registration'
        for index, token in enumerate(unique):
            name = identities[token]
            if name in by_identity:
                duplicates.append({'input_unique_index': index + 1,
                                   'account': by_identity[name],
                                   'same_token': token in old_tokens.values()})
                continue
            account = 'acc' + str(max(int(a[3:]) for a in mapping) + 1)
            folder = Path.home() / ('.kaggle-' + account)
            folder.mkdir(mode=0o700, exist_ok=False)
            fd = os.open(folder / 'access_token', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w') as stream:
                stream.write(token + '\n')
            atomic_private(folder / 'identity.private.json', {'username': name, 'verified_at': now})
            mapping[account] = str(folder)
            by_identity[name] = account
            registered.append({'account': account, 'authenticated': True,
                               'distinct_identity': True, 'gpu_runtime_verified': False,
                               'directory_mode': oct(stat.S_IMODE(folder.stat().st_mode)),
                               'token_mode': oct(stat.S_IMODE((folder / 'access_token').stat().st_mode))})
        for path in paths:
            atomic_private(path, mapping)
    report = {'time': now, 'input_occurrences': len(tokens), 'unique_input_tokens': len(unique),
              'repeated_input_occurrences': len(tokens) - len(unique),
              'existing_accounts_matched': duplicates, 'new_accounts': registered,
              'pool_accounts': len(mapping), 'distinct_pool_identities': len(by_identity),
              'maps_synchronized': len(paths), 'token_values_recorded': False}
    output = ROOT / 'outputs/handoff/v22/account-pool-addition-20261113.json'
    assert not output.exists(), 'Preserve the existing registration receipt'
    atomic_private(output, report)
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'status': 'FAILED', 'error_type': type(error).__name__,
                          'detail': 'No credential or identity is emitted; inspect private registration state.'}), flush=True)
        raise SystemExit(1)
