"""Prove mode-zero palette reads exactly the declared border property.

An earlier arithmetic concern is disproved: 0x910 + 0x5590 = 0x5ea0.
Extra test-owned bytes are deliberately changed to prove their irrelevance.
"""
from pathlib import Path
import itertools,json
from original_runner import Machine
HERE=Path(__file__).resolve().parent;OBJ=0x2100000

class Trace(Machine):
    def __init__(self):
        self.tracing=False;self.reads=set();self.writes=set();super().__init__()
    def load(self,a,n,*args):
        if self.tracing and OBJ+0x5ea0<=a<OBJ+0x7000:
            self.reads.update(range(a-OBJ,a-OBJ+n))
        return super().load(a,n,*args)
    def store(self,a,n,v):
        if self.tracing and OBJ<=a<OBJ+0x7000:
            self.writes.update(range(a-OBJ,a-OBJ+n))
        super().store(a,n,v)

m=Trace();assert m.load(0x1c7478+0x44,4)==0x5f00
rows=[];steps=checks=0
for entry,bank,opacity in itertools.product((0x16831c,0x1692e0),(0,1),(0,128,255)):
    outputs=[]
    for change_property,change_external in ((False,False),(True,False),(False,True)):
        m.zero(OBJ,0x7000);m.store(OBJ+0x4ec,4,bank);m.store(OBJ+0x618,4,opacity)
        prop=bytes(v+(41 if change_property else 0) for v in range(16))
        ext=bytes(v+(41 if change_external else 0) for v in range(16))
        for i,v in enumerate(prop):m.store(OBJ+0x5ea0+i,1,v)
        for i,v in enumerate(ext):m.store(OBJ+0x64a0+i,1,v)
        m.reads=set();m.writes=set();m.tracing=True
        _,count=m.invoke(entry,OBJ);steps+=count;m.tracing=False
        assert m.reads==set(range(0x5ea0,0x5eb0)),(hex(entry),bank,opacity,change_property,change_external,count,sorted(m.reads))
        assert m.writes and max(m.writes)<0x5f00
        actual=[]
        if entry==0x16831c:
            for corner,band in itertools.product(range(4),range(3)):
                start=0x1ac0+corner*0xe80+band*0x260+bank*0x740
                for vertex in range(18):
                    color=prop[(band+vertex%2)*4:(band+vertex%2+1)*4]
                    expected=bytes((*color[:3],color[3]*opacity//255))
                    got=m.bytes(OBJ+start+vertex*32,4);assert got==expected,(hex(start),vertex,got,expected)
                    actual.append(got.hex());checks+=4
        else:
            assert [m.load(0x4fd378+i*4,4) for i in range(8)]==[0,0,1,1,2,2,3,3]
            for side,vertex in itertools.product(range(4),range(8)):
                start=0x54c0+side*0x280+bank*0x140
                color=prop[(vertex//2)*4:(vertex//2+1)*4]
                expected=bytes((*color[:3],color[3]*opacity//255))
                got=m.bytes(OBJ+start+vertex*32,4);assert got==expected,(hex(start),vertex,got,expected)
                actual.append(got.hex());checks+=4
        outputs.append(actual)
        rows.append(dict(entry=f'{entry:08x}',bank=bank,opacity=opacity,
            changed_declared_property=change_property,changed_external_bytes=change_external,
            palette_read_begin=min(m.reads),palette_read_end=max(m.reads)+1,
            last_object_write=max(m.writes),rgba=actual,instructions=count))
    assert outputs[0]!=outputs[1];assert outputs[0]==outputs[2];checks+=2
report=dict(status='passed',cases=len(rows),compared_bytes_and_relations=checks,
    original_instructions=steps,declared_class_bytes=0x5f00,declared_border_property=0x5ea0,
    actual_mode_zero_palette=0x5ea0,rows=rows,
    scope='Actual mode-zero source reads exactly the declared border palette. Changing unrelated test bytes at0x64a0 has no effect. Both-bank writes remain within class storage. Aligned LDL7/LDR0/SDL7/SDR0 copies are explicitly bounded; no general unaligned emulation or PS2 capture claim.')
(HERE/'palette_boundary_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_bytes_and_relations','original_instructions')}))
