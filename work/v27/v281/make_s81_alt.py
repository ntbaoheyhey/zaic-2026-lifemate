from common import HERE
s=(HERE/'launch_public.py').read_text()
s=s.replace("account=REGISTRY[key]['public_account']", "account='acc6' if key=='s81' else REGISTRY[key]['public_account']")
s=s.replace("HERE / 'measurements'", "HERE / 'measurements-s81-account-r02'")
s=s.replace("'-launch-plan-v281.json'", "'-launch-plan-v281-account-r02.json'")
s=s.replace("def main(panel, mode):\n", "def main(panel, mode):\n    assert panel=='s81'\n")
(HERE/'launch_s81_account.py').write_text(s)
