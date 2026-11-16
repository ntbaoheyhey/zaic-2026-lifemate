import argparse,json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
if __name__=='__main__':
 p=Path('work/c-synth/c51-screened/sources.jsonl')
 g=json.loads(p.with_name('generation.json').read_text())
 c.stage(argparse.Namespace(input=p,batch='c51',sha256=g['sources_sha256'],member=None,format='teammate',jobs=2,replaces=None))
