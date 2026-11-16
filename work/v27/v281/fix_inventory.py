from pathlib import Path
p=Path(__file__).with_name('inventory.py');s=p.read_text().replace('except Exception as e:\\n   if','except Exception as e:\n   if');p.write_text(s)
