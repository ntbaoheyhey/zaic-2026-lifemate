from pathlib import Path
h=Path(__file__).parent
p=h/'admission.py';s=p.read_text().replace('import math\nimport kaggle_claims','import math\nfrom common import ROOT\nimport kaggle_claims');p.write_text(s)
p=h/'inventory.py';s=p.read_text().replace("str(ROOT/'scripts'),str(ROOT/'outputs/kaggle/group-sharing-20261105-01')", "str(ROOT/'scripts'),str(ROOT/'outputs/handoff/v22/A/g1/operations-source-v1'),str(ROOT/'outputs/kaggle/group-sharing-20261105-01')");p.write_text(s)
