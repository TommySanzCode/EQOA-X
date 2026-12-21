from pathlib import Path
import hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('quoted_oracle',HERE.parent/'config_strings_native/source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
def program():
    words,raw,pins=base.program();evidence=json.loads((base.base.SOURCE/'source_evidence.json').read_text())
    for address in (0x4a58,0x4abc,0x5364):
        source=base.base.SOURCE/'source'/f'netcnf_{address:08x}.bin';data=source.read_bytes();row=next(r for r in evidence['functions'] if r['module']=='NETCNF' and r['address']==address)
        assert row['contiguous_listing_complete'] and len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
        assert data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(source)]=hashlib.sha256(data).hexdigest()
    return words,raw,pins
class Machine(base.Machine):
    def external(self,address):
        if address not in (0x91c4,0x91bc,0x918c):return super().external(address)
        assert self.pending is None;self.calls.append(address)
        if address==0x91c4:self.r[2]=len(self.cstring(self.r[4]))
        elif address==0x91bc:self.put(self.r[4],self.cstring(self.r[5])+b'\0');self.r[2]=self.r[4]
        else:
            source,destination,size=self.r[4:7];assert size<=1023;self.put(destination,bytes(self.read(source+i,1) for i in range(size)));self.r[2]=0
        self.r[0]=0
def execute(header,environment,arena,program):
    words,raw,_=program;m=Machine(words,raw,environment,arena,b'\0'*1024)
    kind,address,queue,_=header;m.r[4:6]=[base.base.ENV,queue if kind==2 else address]
    returned=m.call([0x4a58,0x4abc,0x5364][kind])&0xffffffff
    result=struct.pack('<8I',0,returned,m.diagnostics,m.class_count,m.class_digest,m.zeros,0,0)
    result+=bytes(m.read(base.base.ENV+i,1) for i in range(0x870))+bytes(m.read(base.base.ARENA+i,1) for i in range(0x800))
    return result,m
