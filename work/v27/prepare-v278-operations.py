"""Derive new-attempt operations from the proven transport; preserve every old plan."""
from pathlib import Path
import py_compile

root = Path(__file__).resolve().parents[2]
work = root / 'work/v27'

def write(name, text):
    path = work / name
    assert not path.exists(), path
    path.write_text(text)
    py_compile.compile(str(path), doraise=True)

text = (work / 'prepare-s3-parity.py').read_text()
text = text.replace('import shutil', 'import shutil\nimport subprocess')
text = text.replace("from v24_release_prepare import notebook, overlay, restore",
                    "from v24_release_prepare import notebook, overlay, restore\nfrom v22_release_guideline import write_files")
text = text.replace("release['source_commit'] = selection['source_commit']",
                    "release['source_commit'] = subprocess.check_output(['git','rev-parse','HEAD'],cwd=root/'.worktrees/ship',text=True).strip()\nassert release['source_commit'] != selection['source_commit']")
needle = "config = load(root / 'work/v27/freeze/G1.json')"
replacement = """ship = root / '.worktrees/ship'
review = load(bus / 'C/v27C-VK2-source.json')
assert review['verdict'] == 'GO'
subprocess.run(['git','diff','--quiet','HEAD','--','scripts','src'],cwd=ship,check=True)
names = subprocess.check_output(['git','ls-files','scripts/*.py','src/*.py'],cwd=ship,text=True).splitlines()
for name in names:
    raw = subprocess.check_output(['git','show',release['source_commit']+':'+name],cwd=ship)
    target = source / 'package' / name
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(raw)
    release['source_sha256']['package/'+name] = sha(target)
for name, pin in review['source_sha256'].items():
    if not name.startswith('tests/'):
        assert sha(source/'package'/name) == pin
for name in write_files(source):
    release['source_sha256'][name] = sha(source/name)
config = load(root / 'work/v27/freeze/G1.json')"""
assert needle in text
text = text.replace(needle, replacement)
text = text.replace('qualification-preparation', 'qualification-preparation-v278')
text = text.replace("('p50', 0, 'acc5'", "('p50', 0, 'acc2'")
text = text.replace("('p30', 0, 'acc6'", "('p30', 0, 'acc4'")
text = text.replace("{shard}-01'", "{shard}-02'")
text = text.replace("plan.update(job=job,", "plan.update(source_commit=release['source_commit'], job=job,")
text = text.replace('v27.7 V7 S3', 'v27.8 VK2/V7 S3')
write('prepare-s3-parity-v278.py', text)

text = (work/'checker/s3-parity-plans.py').read_text()
text = text.replace('qualification-preparation', 'qualification-preparation-v278')
text = text.replace("assert c2['verdict'] == 'GO' and c2['source_commit'] == release['source_commit']",
"""assert c2['verdict'] == 'GO'
vk2 = load(bus / 'C/v27C-VK2-source.json')
assert vk2['verdict'] == 'GO'
for name,pin in vk2['source_sha256'].items():
    if not name.startswith('tests/'):
        assert sha(source/'package'/name) == pin
assert release['source_commit'] != c2['source_commit']""")
text = text.replace('ship-pre-freeze-full-2040.log','vk2-full-r02.log').replace('ship-pre-freeze-ruff-2040.log','vk2-ruff-tracked-r02.log')
text = text.replace('2188','2199').replace("{shard}-01'", "{shard}-02'")
text = text.replace('v27C-S3-parity-plans.json','v27C-S3-parity-plans-v278.json')
write('checker/s3-parity-plans-v278.py', text)

text = (work/'s3-dependency-access.py').read_text()
text = text.replace('qualification-preparation','qualification-preparation-v278').replace('s3-dependency-access','s3-dependency-access-v278')
text = text.replace("['acc5','acc7','acc6','acc15','acc10']", "['acc2','acc7','acc4','acc15','acc10']")
write('s3-dependency-access-v278.py',text)

text = (work/'launch-s3-parity.py').read_text()
text = text.replace('qualification-preparation','qualification-preparation-v278')
text = text.replace('v27C-S3-parity-plans.json','v27C-S3-parity-plans-v278.json')
text = text.replace('s3-dependency-access','s3-dependency-access-v278')
text = text.replace("assert freeze['source_commit']==receipt['source_commit'] and freeze['commit']==receipt['controller_commit']",
"""assert freeze['commit']==receipt['controller_commit']
vk2=load(bus/'C/v27C-VK2-source.json')
assert vk2['verdict']=='GO'
source=load(work/'source/release.json')
for name,pin in vk2['source_sha256'].items():
    if not name.startswith('tests/'):
        assert source['source_sha256']['package/'+name]==pin""")
text = text.replace("plan['source_commit']==freeze['source_commit']", "plan['source_commit']==receipt['source_commit']")
text = text.replace("'attempt':1,", "'attempt':2,")
write('launch-s3-parity-v278.py',text)
print('Prepared four new v27.8 operations and the separate plan checker; no launch or build.')
