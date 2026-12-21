"""Execute concrete Core/Button middle hooks; packet/child factories explicit."""
from pathlib import Path
import importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('private_child_factory',HERE/'original_factory.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
class Machine(base.Machine):
    def __init__(self):
        super().__init__();self.words=base.source.listing()[0]
        for a in(0x14d998,0x166958,0x154368):self.words.pop(a,None)
        self.api=self.service;self.owner=0;self.events=[];self.fail_child=0;self.mutate=False;self.children=0
    def service(self,address):
        args=[self.r[i]&0xffffffff for i in range(4,8)]
        if address==0x14d998:
            self.events.append(dict(kind='packet',entry=address,object=args[0]))
            # Deliberate controlled resource bytes, not a GS packet model.
            self.write(args[0]+0xd0,bytes(range(16)))
            return
        if address in(0x166958,0x154368):
            parent,name,properties,count=args;rows=[]
            for i in range(count):
                key=self.load(properties+i*16,4);bits=self.load(properties+i*16+8,8)
                row=dict(key=key,bits=bits)
                if key in(0x12,0x39,0xc8):row['indirect']=self.bytes(bits&0xffffffff,16).hex()
                rows.append(row)
            self.children+=1
            self.events.append(dict(kind='create',entry=address,parent=parent,name=name,properties=rows))
            self.r[2]=0 if self.children==self.fail_child else 0x3000000+self.children*0x10000
            if self.mutate and self.children==1 and address==0x166958:
                for off,value in((0x91c,1),(0x9f8,0x3456789),(0x9fc,0x87654321),(0xa0c,7),(0xa10,9)):
                    self.store(self.owner+off,4,value)
            return
        raise AssertionError(('Unknown child hook service',hex(address),args))
    def execute(self,entry,blob,ident=0x2500000,width=640,height=448,fail_child=0,mutate=False):
        self.owner=ident;self.events=[];self.children=0;self.fail_child=fail_child;self.mutate=mutate
        self.write(ident,blob);self.store(0x502f10,4,width);self.store(0x502f14,4,height)
        _,count=self.invoke(entry,ident)
        return dict(object_hex=self.bytes(ident,len(blob)).hex(),events=self.events,instructions=count)
def main():
    m=Machine();blob=bytearray((i*29+0xa5)&255 for i in range(2608));blob[0x58:0x98]=b'name\0'+bytes(59)
    rows=[]
    for entry in(0x14d3a4,0x161dbc):rows.append(dict(entry=entry,**m.execute(entry,blob)))
    (HERE/'children_probe.json').write_text(json.dumps(rows,indent=2)+'\n');print(json.dumps(dict(cases=len(rows),instructions=sum(x['instructions']for x in rows))))
if __name__=='__main__':main()
