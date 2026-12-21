"""Execute the original notice→splash→SetFocus nested close path.

This checks the parent integration contract directly from original words; it
does not substitute a successful network/login service or draw a screen.
"""
from pathlib import Path
import hashlib,json,struct
from test_notice import Machine,M32,M64
HERE=Path(__file__).resolve().parent
class ParentMachine(Machine):
    def __init__(self,flags):
        super().__init__((2,2,400,0x86,0,1));self.parent=self.base-0x1330;self.events=[]
        for a in(0x414fd8,0x8c7e18):
            b=(HERE/'source'/f'{a:08x}.analysis.bin').read_bytes();self.code.update(zip(range(a,a+len(b),4),struct.unpack('<%dI'%(len(b)//4),b)))
        self.write(self.base+0x14,self.parent,4);self.write(self.parent+0x20,0x620000,4);self.write(0x620030,0,2);self.write(0x620034,0x414fd8,4)
        self.write(self.base+0x20,0x630000,4);self.write(0x630030,0,2);self.write(0x630034,0x40ef48,4)
        self.write(0x8ffaf4,self.base,4)
        for i,off in enumerate((0x990,0x2640,0x2650,0x2648,0x264c,0x2654)):self.write(self.parent+off,(flags>>i)&1,4)
        self.initial_parent={o:self.read(self.parent+o,4)for o in(0x990,0x2640,0x2650,0x2654)}
    def instruction(self,pc,delay=False):
        if pc==0x414fd8:
            if self.r[6]==0x133:
                assert self.r[4]==self.parent and self.r[5]==self.base and self.r[7]==0 and self.r[8]==0
                self.events.append('parent_message_hidden:'+str(self.field(0x1c)))
            else:
                assert self.r[6]==0x127 and self.r[7]==self.base and self.r[8]==self.parent
                self.events.append('gain_parent')
        if pc==0x40ef48:
            assert self.r[6]==0x127 and self.r[7]==self.base and self.r[8]==self.parent
            self.events.append('lose_notice')
        if pc==0x8c7e18:
            assert self.r[4]==self.parent and self.r[5]==self.parent and self.r[6]==1
            assert self.read(self.parent+0x2648,4)==self.read(self.parent+0x264c,4)==0
            self.events.append('focus_parent_after_flags_clear')
        w=self.code[pc]
        if w>>26==0 and w&63==9:
            assert not delay;rs=(w>>21)&31;rd=(w>>11)&31;target=self.r[rs]&M32;self.r[rd]=pc+8;self.steps+=1;self.visited.add(pc)
            self.instruction(pc+4,True)
            if target in self.code:return target
            self.external(target);return pc+8
        return super().instruction(pc,delay)
    def external(self,a):
        assert a==0x8c42f0 and self.r[5]==13,('unexpected service',hex(a))
        assert self.read(0x8ffaf4,4)==self.parent
        self.events.append('sound_after_parent_focus:13')
    def run_parent(self):
        pc=0x40edf0
        while pc!=0xffff0000:pc=self.instruction(pc)
        assert self.events==['parent_message_hidden:0','focus_parent_after_flags_clear','lose_notice','gain_parent','sound_after_parent_focus:13'],self.events
        assert self.r[29]==0x300000 and all(self.r[i]==v for i,v in self.saved.items())
        assert self.read(0x8ffaf4,4)==self.parent and self.field(0x1c)==0
        assert all(self.read(self.parent+o,4)==v for o,v in self.initial_parent.items())
def main():
    steps=0;visited=set()
    for flags in range(64):
        m=ParentMachine(flags);m.run_parent();steps+=m.steps;visited|=m.visited
    paths=[Path(__file__),HERE/'test_notice.py',HERE/'source_evidence.json']
    report=dict(status='passed',cases=64,original_instructions=steps,visited_words=len(visited),unexpected_services=0,
        ordered_calls=m.events,preserved_parent_fields=['0x990','0x2640','0x2650','0x2654'],
        source_pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},
        scope='Original notice input, splash callback and nested SetFocus notifications. Sound is an observed boundary; no network or renderer execution.')
    (HERE/'tests'/'parent_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
