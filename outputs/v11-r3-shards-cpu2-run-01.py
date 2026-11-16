import concurrent.futures,os,subprocess
from pathlib import Path
script=Path('outputs/v11-r3-generation-cpu2-01.py').read_text().replace("Path('bundle')","Path('../bundle')").replace("'gold/train.jsonl'","'../gold/train.jsonl'").replace("from_pretrained('tokenizer'","from_pretrained('../tokenizer'").replace('tasks[::4]','tasks[::4][:2]')
def run(part):
 out=Path(f'outputs/v11-r3-part{part}-cpu2-01');out.mkdir();(out/'run.py').write_text(script)
 staged=Path(f'outputs/kaggle/v11-r3-expand-part{part}-01/payload');assert (staged/'generation.json').is_file()
 command=['docker','run','--rm','--platform','linux/amd64','--entrypoint','python','-w','/work/out','-e','PYTHONPATH=/work/bundle/src:/work/bundle/scripts:/work/tests','-e','PYTHONDONTWRITEBYTECODE=1']
 for source,target in [(staged,'/work/bundle'),(Path('data/train'),' /work/gold'.strip()),(Path('models/v10-d-main-4bit'),'/work/tokenizer'),(Path('tests'),'/work/tests')]:command+=['--mount',f'type=bind,source={source.resolve()},target={target},readonly']
 command+=['--mount',f'type=bind,source={out.resolve()},target=/work/out','lifemate:pipeline-02-main-e5','run.py']
 with Path(f'outputs/v11-r3-part{part}-cpu2-01.log').open('x') as log:p=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=240)
 return {'part':part,'exit':p.returncode}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 for result in pool.map(run,[0,1,2]):print(result,flush=True)
