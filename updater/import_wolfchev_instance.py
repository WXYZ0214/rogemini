# -*- coding: utf-8 -*-
from pathlib import Path

p = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\db\import\instance_db.yml")
t = p.read_text(encoding="utf-8")
if "Wolfchev" in t:
    print("already present")
else:
    if "Body:" not in t:
        t = t.rstrip() + "\n\nBody:\n"
    block = """
# BEGIN AutoImport Wolfchev Laboratory
  - Id: 5
    Name: Wolfchev's Laboratory
    TimeLimit: 14400
    Enter:
      Map: 1@lhz
      X: 45
      Y: 148
# END AutoImport Wolfchev Laboratory
"""
    p.write_text(t.rstrip() + "\n" + block, encoding="utf-8")
    print("instance_db updated")
