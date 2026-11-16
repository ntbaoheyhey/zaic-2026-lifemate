from common import HERE
p=HERE/'launch_s81_account.py';old=HERE/'launch_s81_account-acc6-unpushed.py';assert not old.exists();old.write_bytes(p.read_bytes())
s=p.read_text().replace("account='acc6'", "account='acc19'").replace('account-r02','account-r03');p.write_text(s)
p=HERE/'alt_source_check.py';(HERE/'alt_source_check-acc6.py').write_bytes(p.read_bytes());s=p.read_text().replace("account='acc6'", "account='acc19'").replace('account-r02','account-r03').replace('acc21 toacc6','acc21 toacc19').replace('v27C-v281-s81-account-source.json','v27C-v281-s81-account-source-r03.json');p.write_text(s)
p=HERE/'collect_public.py';p.write_text(p.read_text().replace('account-r02','account-r03'))
