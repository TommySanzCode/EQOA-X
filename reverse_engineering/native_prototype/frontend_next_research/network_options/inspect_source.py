"""Read selected existing decompiler output; does not execute or modify game code."""
from pathlib import Path
import re,sys
ROOT=Path(__file__).resolve().parents[3]
BASE=ROOT/'native_prototype/front_end_fidelity/source_work'
def bodies():
    found={}
    for path in [BASE/'decompiled_callbacks/decompiled.c',BASE/'decompiled/decompiled.c',BASE/'frontend_focus.c']:
        text=path.read_text();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text))
        for i,m in enumerate(heads):found.setdefault(m[1],text[m.start():heads[i+1].start() if i+1<len(heads) else len(text)])
    return found
if __name__=='__main__':
    all=bodies()
    for arg in sys.argv[1:]:
        if arg in all:print(all[arg])
        else:
            for va,body in all.items():
                if arg.lower() in body.lower():print(va,body.splitlines()[0])
