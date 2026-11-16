"""Independently check the exact account-only s81 launcher delta."""
from common import HERE,ROOT,sha,write,now,load
src=(HERE/'launch_public.py').read_text()
expected=src.replace("account=REGISTRY[key]['public_account']","account='acc19' if key=='s81' else REGISTRY[key]['public_account']").replace("HERE / 'measurements'","HERE / 'measurements-s81-account-r03'").replace("'-launch-plan-v281.json'","'-launch-plan-v281-account-r03.json'").replace('def main(panel, mode):\n',"def main(panel, mode):\n    assert panel=='s81'\n")
assert (HERE/'launch_s81_account.py').read_text()==expected;compile(expected,'alt','exec')
assert load(ROOT/'outputs/handoff/v22/C/v27C-v281-launcher-source.json')['source_sha256']['launch_public.py']==sha(HERE/'launch_public.py')
write(ROOT/'outputs/handoff/v22/C/v27C-v281-s81-account-source-r03.json',{'time':now().isoformat(),'verdict':'GO','scope':'Only s81 public account acc21 toacc19 plus fresh evidence/receipt locations; no model/transport/admission logic change; actual idle/quota still required','source_sha256':sha(HERE/'launch_s81_account.py'),'original_source_sha256':sha(HERE/'launch_public.py'),'producer_metrics_read':False})
print('GO s81 account-only launcher delta')
