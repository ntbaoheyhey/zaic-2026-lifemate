from pathlib import Path
source=Path('outputs/v11-p/bm25-main-diagnosis.local.py').read_text()
source=source.replace('v11-p-main-bm25-gold152-01','v11-p-main-quota-gold152-01').replace('bm25-main-gold-diagnosis-01.json','quota-main-gold-diagnosis-01.json')
exec(compile(source,__file__,'exec'))
