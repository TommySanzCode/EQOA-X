from pathlib import Path
import hashlib,importlib.util,json,struct,sys
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('parser_oracle',HERE.parent/'config_parser_native/source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
def program():
    words,raw,pins=base.program();source=base.SOURCE/'source/netcnf_000046c8.bin';data=source.read_bytes()
    evidence=json.loads((base.SOURCE/'source_evidence.json').read_text())
    row=next(r for r in evidence['functions'] if r['module']=='NETCNF' and r['address']==0x46c8)
    assert row['contiguous_listing_complete'] and len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
    assert data==raw[0xa0+0x46c8:0xa0+0x46c8+len(data)]
    words.update(zip(range(0x46c8,0x46c8+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(source)]=hashlib.sha256(data).hexdigest()
    return words,raw,pins
class Machine(base.Machine):
    def external(self,address):
        if address not in (0x9184,0x9294):return super().external(address)
        assert self.pending is None;self.calls.append(address)
        if address==0x9184:
            value=self.r[4];self.class_count+=1;self.class_digest=((self.class_digest^value)*16777619)&base.MASK
            self.r[2]=4 if 48<=value<=57 else 0x42 if 97<=value<=102 else 0x41 if 65<=value<=70 else 0
        else:
            message=self.cstring(self.r[4]);kind=1 if message.startswith(b'netcnf: ') else 2 if message.startswith(b'invalid quote') else 3 if message.startswith(b'invalid escape') else 4 if message.startswith(b'missing hexa') else 5 if message.startswith(b'invalid extra') else 6 if message in (b'\n',b'\r\n') else 0
            assert kind,(hex(self.r[4]),message);self.diagnostics=(self.diagnostics<<4)|kind;self.r[2]=base.MASK
        self.r[0]=0
def execute(environment,token,program):
    words,raw,_=program;m=Machine(words,raw,environment,b'\xa5'*0x800,token);m.r[4:6]=[base.ENV,base.TOKEN]
    returned=m.call(0x46c8)&base.MASK
    result=struct.pack('<6I',0,returned,m.diagnostics,m.class_count,m.class_digest,0)
    result+=bytes(m.read(base.ENV+i,1) for i in range(0x870))
    return result,m
