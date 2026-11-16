import ast
from common import ROOT,HERE,sha,load,write,now
src=(HERE/'push_s81.py').read_text();tree=ast.parse(src);compile(src,'s81push','exec')
assert "m.main('s81','push')" in src and 'm.live_admission=admission.live_admission' in src
assert 'kernels_push' not in src and 'edit_claims' not in src
assert "review['source_sha256']==sha(path)" in src and "check['admission_sha256']==sha(HERE/'admission.py')" in src
write(ROOT/'outputs/handoff/v22/C/v27C-v281-s81-push-source-r03.json',{'time':now().isoformat(),'verdict':'GO','source_sha256':sha(HERE/'push_s81.py'),'scope':'Only checked s81 acc19 launcher plus checked idle pair admission; no extra action','producer_metrics_read':False})
print('GO s81 checked launch composition')
