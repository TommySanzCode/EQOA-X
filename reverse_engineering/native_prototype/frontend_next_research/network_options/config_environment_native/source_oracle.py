"""Original NETCNF environment assembly: 67ac (NET root + main file), 682c (attachment object + file)
and 6c80 (mode 1 main file then every interface's attachment references; mode 2 single attachment).

Executes the original loader (642c/6378), tokenizer, parser callbacks, grammar, storage, strings
and allocator instructions over authored file images. Filename resolution (63e4), the plain and
identity readers (1118/cb0), acquire/free/release (911c/90cc/9124), strcmp/strncmp/printf/ctype/
memset/memcpy are declared fixtures. Bounded instruction execution, not PS2 runtime observation.
"""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('callbacks_oracle',HERE.parent/'config_callbacks_native/source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
MASK=0xffffffff;ENV=base.ENV;ARENA=base.ARENA;SOURCE=base.SOURCE
FILES=0x550000;FILE_STRIDE=0x10000;FILE_BYTES=0x800;MAX_FILES=4;NAME_BYTES=64;LOCK=0xc860
MAGIC=b'# <Sony Computer Entertainment Inc.>'
PRINTF=dict(base.PRINTF)
PRINTF.update({b'netcnf: dir=%s path=%s\n':(20,2),b'netcnf: reading "%s" as ':(21,1),b'NET_CNF':(22,0),b'ATTACH_CNF':(23,0),b'DIAL_CNF':(24,0),b'???':(25,0),
    b"netcnf: can't load %s (%d)\n":(26,2),b'netcnf: decoding error (magic="':(27,0),b'%c':(28,1),b'")\n':(29,0),b'netcnf: load_attach -> %d\n':(30,1)})
def program():
    words,raw,pins=base.program();evidence=json.loads((SOURCE/'source_evidence.json').read_text())
    for address in (0x642c,0x6378,0x67ac,0x682c,0x6c80):
        source=SOURCE/'source'/f'netcnf_{address:08x}.bin';data=source.read_bytes();row=next(r for r in evidence['functions'] if r['module']=='NETCNF' and r['address']==address)
        assert row['contiguous_listing_complete'] and len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
        assert data==raw[0xa0+address:0xa0+address+len(data)]
        words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(source)]=hashlib.sha256(data).hexdigest()
    assert raw[0xa0+0x9ee0:0xa0+0x9ee0+37]==MAGIC+b'\0'
    return words,raw,pins
class Machine(base.Machine):
    def __init__(self,words,raw,environment,arena,files):
        super().__init__(words,raw,environment,arena)
        # Authored file images are read-only fixture storage; the lock word is the original 0xc860 global.
        self.files={}
        for i,(name,result,image) in enumerate(files):
            address=FILES+i*FILE_STRIDE;assert len(image)<=FILE_BYTES and len(name)<NAME_BYTES
            self.ranges.append((address,address+FILE_BYTES,False))
            for j,b in enumerate(image.ljust(FILE_BYTES,b'\0')):self.mem[address+j]=b
            if name not in self.files:self.files[name]=(address,result)
        self.ranges.append((LOCK,LOCK+4,True));self.write(LOCK,0xabcddcba,4)
    def strn(self,address,count):
        out=bytearray()
        for i in range(count):
            b=self.read(address+i,1)
            if not b:break
            out.append(b)
        return bytes(out)
    def external(self,address):
        if address not in (0x63e4,0x1118,0xcb0,0x911c,0x90cc,0x9124,0x91cc,0x9294,0x9184):return super().external(address)
        assert self.pending is None;self.calls.append(address);a,b,c=self.r[4:7];self.r[2]=0
        if address==0x63e4:
            self.events.append([40,a,b,0]);self.r[2]=b if b and self.read(b,1) else 0   # identity resolver fixture: null/empty names resolve to null
        elif address in (0x1118,0xcb0):
            name=self.cstring(a);self.events.append([41 if address==0x1118 else 42,a,0,0]);entry=self.files.get(name)
            if entry is None:self.r[2]=(-3)&MASK
            else:
                image,result=entry
                if not result&0x80000000:self.write(b,image,4)
                self.r[2]=result&MASK
        elif address==0x911c:self.events.append([43,a,0,0]);self.write(a,0x12345678,4)
        elif address==0x90cc:self.events.append([44,a,0,0])
        elif address==0x9124:self.events.append([45,a,0,0])
        elif address==0x91cc:
            # strncmp: compare at most c bytes, stopping after a terminator; only the zero test is observed.
            result=0
            for i in range(c):
                x,y=self.read(a+i,1),self.read(b+i,1)
                if x!=y:result=1 if x>y else MASK;break
                if not x:break
            self.r[2]=result
        elif address==0x9184:
            self.class_count+=1;self.class_digest=((self.class_digest^a)*16777619)&MASK
            self.r[2]=8 if a in (9,10,11,12,13,32) else 4 if 48<=a<=57 else 0x42 if 97<=a<=102 else 0x41 if 65<=a<=70 else 0
        else:
            text=self.cstring(a);kind,count=PRINTF[text];self.events.append([kind]+list(self.r[5:5+count])+[0]*(3-count));self.r[2]=MASK
        self.r[0]=0
def execute(header,environment,arena,files,program):
    words,raw,_=program;m=Machine(words,raw,environment,arena,files)
    kind=header[0];m.r[4]=ENV;entry={0:0x67ac,1:0x682c,2:0x6c80}[kind]
    returned=m.call(entry)&MASK
    events=m.events[:128];assert len(m.events)<=128,len(m.events)
    result=struct.pack('<8I',0,0,returned,len(m.events),m.class_count,m.class_digest,m.read(LOCK,4),0)
    result+=b''.join(struct.pack('<4I',*e) for e in events)+b'\0'*(16*(128-len(events)))
    result+=bytes(m.read(ENV+i,1) for i in range(0x870))+bytes(m.read(ARENA+i,1) for i in range(0x800))
    assert len(result)==6288
    return result,m
