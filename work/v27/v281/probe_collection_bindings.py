"""Exercise actual local launch bindings before terminal public output arrives."""
from common import job
from collect_public import identity
for key in ('s81', 's82', 's83'):
    work, plan, pre, claim = identity(job(key))
    print(key, claim['account'], 'LOCAL_COLLECTION_BINDING_PASS', flush=True)
