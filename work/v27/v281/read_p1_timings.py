from common import ROOT, load
for directory in sorted((ROOT / 'outputs/kaggle').glob('v27b-*-p1-*')):
    path = directory / 'collected/wall-result.json'
    if path.is_file() and any(x in directory.name for x in ('c720-', 's2pre-', 's3-')):
        wall = load(path)
        print(directory.name, wall)
