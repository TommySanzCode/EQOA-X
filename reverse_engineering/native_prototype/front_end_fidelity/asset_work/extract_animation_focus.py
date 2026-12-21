from pathlib import Path
import re
HERE=Path(__file__).resolve().parent
source=(HERE.parent/'source_work/decompiled_callbacks/decompiled.c').read_text()
chunks=re.split(r'(?=/\* ===== [0-9a-f]{8} )',source)
for addr in ('00404ca8','004053c0'):
    part=next(c for c in chunks if c.startswith('/* ===== '+addr+' '))
    (HERE/(addr+'_animation.c')).write_text(part)
for part in chunks:
    if 'DAT_004933e8 = 0;' in part or ('DAT_0047e180 = 0xffffffff;' in part):
        addr=re.search(r'/\* ===== ([0-9a-f]{8})',part)[1]
        (HERE/(addr+'_animation_init.c')).write_text(part)
        print(addr)
print('Extracted two source animation functions read-only.')
