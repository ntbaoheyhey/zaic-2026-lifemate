from pathlib import Path
p=Path(__file__).with_name('prepare.py')
s=p.read_text().replace("sys.path.insert(0,str(ROOT/'.worktrees/ship/scripts'))", "sys.path.append(str(ROOT/'.worktrees/ship/scripts'))")
p.write_text(s)
