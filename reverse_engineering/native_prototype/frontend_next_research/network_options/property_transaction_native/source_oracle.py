from pathlib import Path
import csv,hashlib,importlib.util,struct
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('transaction_original',BASE/'widget_property_lifecycle_contract/original.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
LIVE=0x2100000;CLASS=0x2400000;HEAP=0x2600000;PROPERTIES=0x2500000
class Words(dict):
    def __init__(self,values):super().__init__(values);self.visited=set()
    def __getitem__(self,key):self.visited.add(key);return super().__getitem__(key)
class Machine(source.Machine):
    def __init__(self):
        super().__init__();path=BASE/'font_render_contract/source/0014c93c.instructions.tsv';selected={}
        for row in csv.DictReader(path.open(),delimiter='\t'):
            address=int(row['address'],16);raw=bytes.fromhex(row['bytes']);assert source.source.elf.raw(self.data,address,4)==raw;selected[address]=int.from_bytes(raw,'little')
        assert len(selected)==61 and set(selected)==set(range(0x14c93c,0x14ca30,4));self.words.update(selected)
        for a in (0x11b6f0,0x1acc20,0x19fefc,0x14b6d0,0x11b728,0x3000000,0x3000100):self.words.pop(a,None)
        self.words=Words(self.words)
        self.pins[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest();self.pins[str(Path(__file__))]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    def service(self,entry):
        a,b,c,d,e=self.r[4:9];a&=0xffffffff;b&=0xffffffff;c&=0xffffffff;d&=0xffffffff;e&=0xffffffff
        if entry==0x19fefc:
            self.write(a,self.bytes(b,c));self.r[2]=a;return
        if entry==0x11b6f0:event=[entry,a,0 if self.header[3]else HEAP,0,0,0]
        elif entry==0x1acc20:event=[entry,a,0,0,0,0]
        elif entry==0x14b6d0:event=[entry,a,b,c,d,0]
        elif entry in (0x3000000,0x3000100):event=[entry,a,b,c,d,e]
        elif entry==0x11b728:event=[entry,a,0,0,0,0];self.release_attempted=True
        else:raise ValueError(hex(entry))
        self.events.append(event)
        if self.header[2]and len(self.events)==self.header[2]:raise source.Stop()
        mode=self.header[1]
        if entry==0x11b6f0:
            self.live_allocation=not self.header[3];self.r[2]=event[2]
            if mode==1:self.store(LIVE+0x4c,4,CLASS+0x200)
        elif entry==0x14b6d0:
            assert c==PROPERTIES and d==1;value=self.header[6]|self.header[7]<<32;self.store(b+0x50,8,value)
            if mode==2:self.store(LIVE+0x4c,4,CLASS+0x200)
            self.r[2]=0
        elif entry in (0x3000000,0x3000100):
            assert d==PROPERTIES and e==1
            if mode==3:
                for at in (a,b,c):self.store(at+0x58,8,0xa1a2a3a4a5a6a7a8)
            self.r[2]=self.header[4]|self.header[5]<<32
        elif entry==0x11b728:
            self.live_allocation=False
            if mode==4:self.store(LIVE+0x60,8,0xb1b2b3b4b5b6b7b8)
            self.r[2]=0
        else:self.r[2]=0
def execute(header,live,classes,heap,m):
    m.header=header;m.events=[];m.live_allocation=False;m.release_attempted=False;m.write(LIVE,live);m.write(CLASS,classes);m.write(HEAP,heap)
    status=failed=0;result=0x1122334455667788
    try:result,_=m.invoke(0x14c93c,LIVE,PROPERTIES,1)
    except source.Stop:status=3;failed=m.events[-1][0]
    out=struct.pack('<8I',status,failed,int(m.live_allocation),int(m.release_attempted),len(m.events),result&0xffffffff,(result>>32)&0xffffffff,0)
    out+=b''.join(struct.pack('<6I',*event)for event in m.events)+bytes(24*(8-len(m.events)))+m.bytes(LIVE,0x1000)+m.bytes(CLASS,0x400)+m.bytes(HEAP,0x3000)
    assert len(out)==17632;return out,m.steps
