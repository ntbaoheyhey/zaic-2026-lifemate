exec(open('outputs/cleanup/2026-11-04-v2/cleanup_fs.py').read().split('remote={')[0])
items=[('outputs/model-research/PhoWhisper-medium/pytorch_model.bin','hf download vinai/PhoWhisper-medium --revision 55a7e3eb6c906de891f8f06a107754427dd3be79 --local-dir outputs/model-research/PhoWhisper-medium'),('outputs/model-research/PhoWhisper-medium/model.safetensors','hf download vinai/PhoWhisper-medium --revision 55a7e3eb6c906de891f8f06a107754427dd3be79 --local-dir outputs/model-research/PhoWhisper-medium; rebuild with torch.load(weights_only=True,map_location=cpu), omit tied proj_out.weight, save contiguous tensors with safetensors without dtype change; exact recipe and torch2.15.0 in retained download-manifest.json')]
for name in ['v7-b-asr2-convert-8bit-01','v6-asr-ft-convert-bf16-01','v6-asr-ft-convert-8bit-01']:
 run=json.load(open(R/'outputs'/name/'run.json'));src=run['source'];p=f'outputs/{name}/original-format/model.safetensors';cmd=f'PYTHONPATH=src:scripts .venv/bin/python -c "import sys; from pathlib import Path; sys.path.insert(0,\'scripts\'); from convert_finetuned_asr_mlx import restore_names; restore_names(Path(\'{src}/model.safetensors\'), Path(\'outputs/{name}/original-format/model.safetensors\'))"';items.append((p,cmd))
for name,cmd in items:
 p=R/name
 if not p.exists():continue
 why=check(p.parent)
 if why:skip(name,why);continue
 n=delete_file(p,'E',cmd,'Redundant pinned upstream or reproducible conversion intermediate; retained source and exact hashes recorded');print('DELETED E',name,n/2**30,flush=True)
