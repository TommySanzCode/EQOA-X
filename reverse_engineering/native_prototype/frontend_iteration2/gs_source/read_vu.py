from pathlib import Path
import re,sys
root=Path(__file__).resolve().parents[3]
lo,hi=(int(x,16) for x in sys.argv[1:3])
for line in (root/'vu_research/raster_disassembly.txt').read_text().splitlines():
    m=re.match(r'^([0-9A-F]{3}) \|',line)
    if m and lo<=int(m[1],16)<=hi: print(line)
