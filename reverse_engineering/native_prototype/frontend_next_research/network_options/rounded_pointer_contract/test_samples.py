"""Execute original table initializer's needed rounded-pointer loop samples."""
from pathlib import Path
import json,struct
from original_runner import Machine
from source_tools import get,sha
HERE=Path(__file__).resolve().parent
angles=[base+(n*16384)//7 for base in(32768,-16384,16384,0)for n in range(8)]
def table_index(angle):
    a=abs(angle)%65536
    if a>32767:a-=32768
    return 32768-a if a>16383 else a
indices=sorted({table_index(a+offset)for a in angles for offset in(0,16384)})
m=Machine();rows=[];steps=0
for index in indices:
    word,count=m.sample(index);steps+=count
    rows.append(dict(index=index,word=f'{word:08x}',value=struct.unpack('<f',struct.pack('<I',word))[0],instructions=count))
table={r['index']:int(r['word'],16)for r in rows};angle_rows=[]
def word_at(angle):
    index=abs(angle)%65536;neg=angle<0
    if index>32767:index-=32768;neg=not neg
    if index>16383:index=32768-index
    return table[index]^(0x80000000 if neg else 0)
for angle in angles:
    actual=[]
    for address,shift in((0x14c760,16384),(0x14c6c4,0)):
        _,count=m.invoke(address,angle);steps+=count;actual.append(m.f[0]);assert actual[-1]==word_at(angle+shift)
    angle_rows.append(dict(angle=angle,cos=f'{actual[0]:08x}',sin=f'{actual[1]:08x}'))
report=dict(status='passed',samples=len(rows),original_instructions=steps,rows=rows,
    original_lookup_calls=len(angles)*2,angles=angle_rows,
    constants={hex(a):get(m.data,a,8).hex()for a in(0x4fccc8,0x4fccd0)},
    scope='Original initializer loop entered with a controlled valid index at14edc4 and stopped immediately after its actual SWC1 table store. Original conversion/multiply/divide/sin helpers execute; this is not a whole16385-entry initialization or target capture.')
(HERE/'sample_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','samples','original_instructions','original_lookup_calls')}))
