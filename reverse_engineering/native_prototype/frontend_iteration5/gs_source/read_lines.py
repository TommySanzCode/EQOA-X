from pathlib import Path
import sys
p=Path(sys.argv[1]);start,end=map(int,sys.argv[2:4])
for i,line in enumerate(p.read_text(encoding='utf-8').splitlines(),1):
    if start<=i<=end:print(f'{i}: {line}')
