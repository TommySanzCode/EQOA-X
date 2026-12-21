from pathlib import Path
import itertools,json,random,struct
from original import Machine,TEXT,STATE,OUTPUT
from measurement_model import Font
from layout_model import layout
from navigation_model import flt
HERE=Path(__file__).resolve().parent;OBJ=0x2550000;ELLIPSIS=0x2560000
FIELDS={'x':0x5a0,'y':0x5a4,'width':0x5ac,'height':0x5b0,'bias':0x5d4,'border':0x8d4,'left':0x98c,'right':0x990,'top':0x994,'bottom':0x998,'pad_x':0x99c,'pad_y':0x9a0,'horizontal':0x9a4,'vertical':0x9a8,'spacing':0x9ac,'mode':0x9b4,'scale':0x9b8,'truncate':0x9d0,'previous_x':0x918,'previous_y':0x91c}
def original_layout(m,text,p):
    m.zero(OBJ,0xa00);m.write(TEXT,text);m.write(ELLIPSIS,p.get('ellipsis',b'...\0'))
    # Explicit measurement service runs original PFont chain separately; it
    # leaves exactly the live state used by the following original label call.
    bounds,_=m.measure(p.get('ellipsis',b'...\0').split(b'\0')[0],p['scale'],p.get('spacing',0));ew=int(flt(bounds[3]))
    m.write(TEXT,text);m.store(OBJ+0x924,4,TEXT);m.store(OBJ+0x928,4,ELLIPSIS);m.store(OBJ+0x930,4,ew)
    for key,off in FIELDS.items():m.store(OBJ+off,4,p.get(key,1 if key in('mode','truncate','vertical')else 0))
    events=[]
    def api(a):
        if a==0x3000010:events.append((m.r[5]&0xffffffff,m.r[6]&0xffffffff));return
        raise AssertionError(('Unmodelled call',hex(a)))
    m.store(0x1c4294,4,0x3000010);m.api=api
    _,n=m.invoke(0x154988,OBJ)
    return [m.load(OBJ+off,4)for off in(0x910,0x914,0x918,0x91c,0x97c,0x92c)],events,n
def main():
    raw=(HERE.parent/'font_recovery/assets/JAPANESE.PF').read_bytes();font=Font(raw);m=Machine(raw);m.setup();rows=[];cases=steps=values=0
    default_ellipsis=m.bytes(0x502ff8,12).split(b'\0')[0];assert default_ellipsis==b'...',default_ellipsis
    fixtures=[]
    for i,text in enumerate((b'Network Settings',b'Add Setting',b'Edit Setting',b'Delete Setting',b'Test Connection ')):
        p=dict(x=180*16 if not i else 0,y=10*16 if not i else 0,width=(280 if not i else 320)*16,height=(26 if not i else 28)*16,scale=0x3f1930bd if not i else 0x3f2e147a,horizontal=1 if not i else 0,pad_x=0 if not i else 20*16)
        fixtures.append((text+b'\0',p))
    for mode,ha,va,width in itertools.product((0,1,2),(-1,0,1,2,3),(0,1,3,4,5),(0,400,1800,5000)):
        p=dict(mode=mode,horizontal=ha,vertical=va,x=-240,y=128,width=width,height=448,scale=0x3f2e147a,pad_x=32,pad_y=16,left=16,right=32,top=48,bottom=64,border=8,bias=4,previous_x=23,previous_y=-12)
        fixtures.append((b'Test Connection \0',p))
    for text in ('A','AB','日本語',''):
        for width in(-100,0,10,90,300,800):
            fixtures.append((text.encode()+b'\0',dict(x=0,y=0,width=width,height=448,scale=0x3f2e147a)))
    for text,p in fixtures:
        expected,size,ew=layout(font,text,p);actual,events,n=original_layout(m,text,p)
        assert actual==[v&0xffffffff for v in expected],(text,p,actual,expected)
        assert events==([]if size is None else[tuple(v&0xffffffff for v in size)]),(p,events,size)
        cases+=1;steps+=n;values+=6+len(events)*2
        if cases<=5:rows.append(dict(text=text[:-1].decode(),properties=p,output=actual,ellipsis_width=ew))
    report=dict(status='passed',cases=cases,original_instructions=steps,compared_values=values,initial_labels=rows,default_ellipsis_hex=default_ellipsis.hex(),scope='Original154988/154d88 with actual PFont measurement and metrics including truncation. Valid bounded printing UTF8; exceptional missing truncation glyph/control sequences excluded. Finite binary32/CVT truncation reference, not actual PS2 execution.')
    (HERE/'layout_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','original_instructions','compared_values')}))
if __name__=='__main__':main()
