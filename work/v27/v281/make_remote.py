from common import HERE,B
s=(B/'export_remote.py').read_text().replace("startswith('v27lb-')", "startswith('v27b-')").replace("plan['session'] == 'V27LB'", "plan['session'] == 'V27'")
s=s.replace("'coefficients': [0.5, 0.5]", "'coefficients': plan['spec']['soup']['coefficients']").replace("= [0.5, 0.5]", "= plan['spec']['soup']['coefficients']")
s=s.replace("result['provenance']['soup_second'] = second", "result['provenance']['soup_second'] = second\n        from v23_soup import parent_specs\n        result['provenance']['soup_parents'] = parent_specs(plan['spec'])")
(HERE/'export_remote.py').write_text(s)
