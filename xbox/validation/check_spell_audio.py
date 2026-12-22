"""Check an installed Frontiers data directory, including all effect sound aliases."""
import argparse
from collections import Counter
from pathlib import Path
import math
import struct

def inspect(data, alternate_index=None):
    index=alternate_index or data/'sounds.idx'
    raw=list(struct.iter_unpack('<8I4f',index.read_bytes()))
    if not (0<len(raw)<=1024) or any(a[0]>=b[0] for a,b in zip(raw,raw[1:])):
        raise ValueError('Sound index must be sorted, unique and fit the runtime table')
    bank=(data/'sounds.bin').stat().st_size
    for k,at,size,frames,rate,ch,codec,repeat,volume,pan,radius,gain in raw:
        if not (at+size<=bank and ch in (1,2) and frames and repeat<=frames and
                rate>0 and (codec==1 and size==4*frames or codec==0 and frames%28==0 and size==16*ch*(frames//28))
                and all(math.isfinite(v) for v in (volume,pan,radius,gain))):
            raise ValueError(f'Invalid audio record {k:#010x}')
    names={r[0]:r for r in raw}
    events=(data/'spells.bin').read_bytes()
    hits=Counter()
    scripts=with_audio=pos=0
    for fx,offset,a,b,c in struct.iter_unpack('<5I',(data/'spells.idx').read_bytes()):
        if offset!=pos or pos+44*(a+b+c)>len(events):raise ValueError(f'Invalid script offsets {fx:#010x}')
        pos+=44*(a+b+c)
        effects=[e[2] for e in struct.iter_unpack('<iiIii6f',events[offset:pos]) if e[0]==11]
        hits.update(effects)
        scripts+=1
        with_audio+=bool(effects)
    if pos!=len(events) or not hits:raise ValueError('No usable effect scripts')
    absent=hits.keys()-names.keys()
    if absent:raise ValueError(f'{sum(hits[k] for k in absent)} spell sound events reference {len(absent)} unknown sound sprites')
    if any(names[k][10]<=0 or names[k][11]<=0 for k in hits):raise ValueError('Silent sprite metadata')
    return dict(records=len(raw),scripts=scripts,scripts_with_audio=with_audio,sprites=len(hits),events=sum(hits.values()))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path,help='EQOA/data in the converted game')
    parser.add_argument('--index',type=Path,help='validate a proposed index against installed files')
    args=parser.parse_args()
    print(inspect(args.data,args.index))
