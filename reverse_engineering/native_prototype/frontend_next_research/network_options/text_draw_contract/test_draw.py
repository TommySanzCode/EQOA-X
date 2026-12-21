from pathlib import Path
import json,itertools
from original_draw import Machine,STATE,TEXT,base
from navigation_model import bits,flt
HERE=Path(__file__).resolve().parent
def main():
    rawfont=(HERE.parent/'font_recovery/assets/JAPANESE.PF').read_bytes();m=Machine(rawfont);m.setup();cases=steps=values=0;rows=[]
    for raw,spacing,count,ret in itertools.product((b'ABCDEF\0',b'A\xc3\xa9BC\0',b'\0'+bytes(12)),(-33,-17,-16,-1,0,15,16,33),(0,1,2,3,0x7ffffffe,0x7fffffff),(-1,0,1)):
        m.store(0x502890,4,0x7fffffff);m.store(0x50288c,4,bits(-1.));m.store(0x502888,4,0x2600000)
        _,events,n=m.invoke_draw(raw,0x3f2e147a,-17,47,spacing,0,count,ret)
        if raw[0]==0:assert events==[]
        else:
            clipped=raw.split(b'\0')[0]if count in(0,0x7ffffffe,0x7fffffff)else raw[:count].split(b'\0')[0]
            expected=[('packet_begin',0x503900,0x2600000),('draw',TEXT,clipped.hex(),0x503900,0x300000,0x3f2e147a,(spacing>>4)&0xffffffff,bits(-2.),bits(0.))]
            if ret!=-1:expected +=[('packet_finish',0x503900,0),('packet_end',0x503900),('queue',0x2600000)]
            assert events==expected,(raw,spacing,count,ret,events,expected)
            assert m.load(0x502888,4)==(0x2600000 if ret==-1 else m.packet_end)
        cases+=1;steps+=n;values+=len(events)*3+1
    # Same cached raw spacing preserves the previous integer font spacing.
    # Draw rounds down; measure changes it only when the raw value changes.
    for spacing in(-33,-17,-1,0,1,17,33):
        m.setup();m.invoke_draw(b'A B\0',0x3f2e147a,0,0,spacing,0,0)
        pixel=m.load(STATE+0x3c,4);assert pixel==(spacing>>4)&0xffffffff
        m.words=base.SOURCE[1]
        bounds,n=m.measure(b'A B',0x3f2e147a,spacing);steps+=n
        assert m.load(STATE+0x3c,4)==pixel
        m.words=m.draw_words
        rows.append(dict(raw_spacing=spacing,effective_after_draw=spacing>>4,measure_bounds=[flt(v)for v in bounds]));cases+=1
    report=dict(status='passed',cases=cases,original_instructions=steps,compared_values=values,shared_spacing_rows=rows,
        scope='Original1005a0/152a54/scalar font setters with explicit packet and whole-text draw services. Checks real temporary byte cuts/restoration, exact success/failure queue order, signed coordinates and shared cache effects. Full glyph rendering remains separate.')
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','original_instructions','compared_values')}))
if __name__=='__main__':main()
