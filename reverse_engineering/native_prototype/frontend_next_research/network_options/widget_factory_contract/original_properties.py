from pathlib import Path
import importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path.insert(0,str(BASE/'initial_composition_contract'))
from original_runner import Machine as Parent
spec=importlib.util.spec_from_file_location('factory_words',HERE/'source.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
ALL=source.listing()[0]
CLASSES={c['address']:c for c in json.loads((BASE/'initial_composition_contract/source_evidence.json').read_text())['classes']}
OBJ=0x2500000;PROPS=0x2700000;DATA=0x2800000
class Machine(Parent):
    def __init__(self):
        super().__init__();self.words={a:w for a,w in ALL.items()if not 0x11b6f0<=a<0x11b728};self.api=self.service;self.events=[];self.allocations=[]
    def service(self,a):
        if a==0x11b6f0:
            assert self.r[4]&0xffffffff==32
            addr=0x2600000+len(self.allocations)*32;self.write(addr,bytes([0xa5])*32);self.allocations.append(addr);self.r[2]=addr
        else:raise AssertionError(('Unmodelled property service',hex(a)))
    def chain(self,cls):
        chain=[]
        while cls:chain.append(CLASSES[cls]);cls=CLASSES[cls]['parent']
        return chain[::-1]
    def sorted_tables(self,cls):
        steps=0
        for c in self.chain(cls):
            table=c['property_table'];n=len(c['properties'])
            self.write(table,bytes.fromhex(c['table_hex']))
            _,count=self.invoke(0x1523b0,table,n);steps+=count
            expected=b''.join(struct.pack('<5I',p['key'],p['bytes'],p['setter'],p['destination'],p['default_address'])for p in sorted(c['properties'],key=lambda p:p['key']))
            assert self.bytes(table,n*20)==expected
        return steps
    def apply(self,cls,values,defaults=False,chain=True):
        size=CLASSES[cls]['object_bytes'];self.write(OBJ,bytes((i*29+0xa5)&255 for i in range(size)))
        self.allocations=[];self.events=[];n=self.sorted_tables(cls)
        if defaults:
            for c in self.chain(cls)if chain else [CLASSES[cls]]:
                _,count=self.invoke(0x14c5c0,c['address'],OBJ);n+=count
        for i,(key,value)in enumerate(values):
            if isinstance(value,bytes):self.write(DATA+i*32,value);value=DATA+i*32
            self.write(PROPS+i*16,struct.pack('<IIQ',key,0xa5a5a5a5,value&0xffffffffffffffff))
        _,count=self.invoke(0x14b6d0 if chain else 0x14c5e4,cls,OBJ,PROPS,len(values));n+=count
        return dict(object_hex=self.bytes(OBJ,size).hex(),allocations=[dict(address=a,hex=self.bytes(a,32).hex())for a in self.allocations],instructions=n)
def main():
    m=Machine();rows=[]
    for cls in CLASSES:
        values=[(8,17),(9,35),(0x12,bytes(range(16))),(0x11,1),(0xffffffff,0)]
        r=m.apply(cls,values,True);rows.append(dict(class_name=CLASSES[cls]['name'],**r))
    (HERE/'properties_probe.json').write_text(json.dumps(rows,indent=2)+'\n')
    print(json.dumps(dict(classes=len(rows),instructions=sum(r['instructions']for r in rows),allocations=sum(len(r['allocations'])for r in rows))))
if __name__=='__main__':main()
