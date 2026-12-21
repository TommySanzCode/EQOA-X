"""Original label callers, stopping at the configured draw submission service."""
from original_draw import Machine as DrawMachine,OBJ,TEXT
ELLIPSIS=TEXT+0x1000
class Machine(DrawMachine):
    def __init__(self,font):
        super().__init__(font)
        self.words={a:w for a,w in self.draw_words.items()if 0x1546b4<=a<0x1547b4}
    def service(self,a):
        assert a==0x152a54,hex(a)
        ptr=self.r[9]&0xffffffff
        assert ptr in(TEXT,ELLIPSIS),hex(ptr)
        self.events.append([self.f[12],*[self.r[j]&0xffffffff for j in range(4,9)],0 if ptr==TEXT else 1])
    def label(self,values,limited):
        # Exact native Label order, with integer words retaining all 32 bits.
        scale,px,py,spacing,x,bias,width,border,pad,right,ew,truncated,limit,body,ellipsis=values
        fields={0x9b8:scale,0x918:px,0x91c:py,0x9ac:spacing,0x5a0:x,0x5d4:bias,
            0x5ac:width,0x8d4:border,0x99c:pad,0x990:right,0x930:ew,
            0x97c:truncated,0x92c:limit,0x924:TEXT if body else 0,0x928:ELLIPSIS if ellipsis else 0}
        self.write(OBJ,bytes(0xa00))
        for offset,value in fields.items():self.store(OBJ+offset,4,value)
        before=self.bytes(OBJ,0xa00);self.events=[]
        _,steps=self.invoke(0x1546b4 if limited else 0x154768,OBJ)
        assert self.bytes(OBJ,0xa00)==before
        return self.events[:],steps
