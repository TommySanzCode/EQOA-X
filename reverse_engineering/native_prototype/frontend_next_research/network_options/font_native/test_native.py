"""Native bounded PF/UTF-8 operations versus unchanged original instructions."""
from pathlib import Path
import ctypes,hashlib,json,os,random,struct,subprocess,sys
HERE=Path(__file__).resolve().parent;RECOVERY=HERE.parent/'font_recovery';ROOT=HERE.parents[3]
sys.path.insert(0,str(RECOVERY))
from test_font import Original,Font,FONT,RENDERER,OUTPUT,TEXT,program,MASK,signed
from test_upload import Upload,PACKET,RECORD,BUFFER
U8=ctypes.c_uint8;U64=ctypes.c_uint64;PTR=ctypes.c_void_p
OK,MISSING,END,MALFORMED,ATSTART,OWNED,INVALID,UNSUPPORTED,SMALL,GLYPH=range(10)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def buffer(raw):return ctypes.create_string_buffer(raw)
def sentinel(n=17):return (U64*n)(*([0x55555555]*n))
def native():
    out=HERE/'host';out.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    result=subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fstack-usage','-static-libgcc','-static-libstdc++','-shared',str(HERE/'font.cpp'),str(HERE/'bridge.cpp'),'-o',str(out/'font.dll')],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env);(out/'compile.log').write_text(result.stdout);result.check_returncode()
    dll=ctypes.CDLL(str(out/'font.dll'))
    dll.native_lookup.argtypes=[PTR,ctypes.c_size_t,ctypes.c_int32,PTR]
    dll.native_cell.argtypes=[PTR,ctypes.c_size_t,ctypes.c_int32,PTR,ctypes.c_size_t,PTR,ctypes.c_uint32]
    dll.native_palette.argtypes=[PTR,ctypes.c_size_t,ctypes.c_int32,PTR,ctypes.c_size_t]
    dll.native_cursor.argtypes=[PTR,ctypes.c_size_t,ctypes.c_size_t,ctypes.c_uint32,PTR]
    dll.native_alias_checks.argtypes=[PTR,ctypes.c_size_t]
    return dll
def original_cell(p,raw,g):
    width=(g.width+9)&~7;height=(g.height+5)&~3;size=width*height//2
    m=Upload(p,raw)
    for off,value in[(0x370,FONT+g.face),(0x388,PACKET),(0x384,512),(0x354,0x8c100)]:m.store(RENDERER+off,4,value)
    for off,value in[(0x35c,20),(0x35e,width),(0x360,height),(0x364,128)]:m.store(RENDERER+off,2,value)
    for i,v in enumerate((BUFFER,BUFFER,0,0,0,0)):m.store(PACKET+4*i,4,v)
    m.store(RECORD+8,4,0);m.store(RECORD+0x10,4,FONT+g.face);m.store(RECORD+0x14,4,FONT+g.bitmap)
    result,n=m.invoke(0x18b000,RENDERER,RECORD);assert result==1
    packet=bytes(m.load(BUFFER+i,1)for i in range(m.load(PACKET,4)-BUFFER))
    offset=packet.find(struct.pack('<QQ',0x0800000000000000+(size+15)//16,0));assert offset>=0 and offset%16==0
    return width,height,packet[offset+16:offset+16+size],n
def pin_program():
    p=program();path=RECOVERY/'source/0018b000.bin';row=next(r for r in json.loads((RECOVERY/'source_evidence.json').read_text())['functions']if r['address']==0x18b000);assert sha(path)==row['sha256'];raw=path.read_bytes()
    p.update(zip(range(0x18b000,0x18b000+len(raw),4),struct.unpack('<%dI'%(len(raw)//4),raw)));return p
def main():
    frozen={str(p):sha(p)for folder in(RECOVERY,HERE.parent/'font_geometry')for p in folder.rglob('*')if p.is_file()and '__pycache__'not in str(p)}
    d=native();p=pin_program();assets=json.loads((RECOVERY/'asset_evidence.json').read_text())['assets'];rng=random.Random(0x18a670)
    lookup_cases=cell_cases=palette_cases=instructions=payload_bytes=checks=0;fonts=[]
    for name in('JAPANESE.PF','EUROPEAN.PF'):
        path=RECOVERY/'assets'/name;assert sha(path)==next(r['sha256']for r in assets if r['disc_path'].endswith(name))
        raw=path.read_bytes();font=Font(raw);owned=buffer(raw);original=Original(p,raw);original.store(RENDERER+0x380,4,FONT)
        codes=set(range(256));codes.update((-1,0x7fffffff,0xd818));codes.update(rng.randrange(0x110000)for _ in range(2000));unique={}
        for face in font.faces:
            for first,last,_,_ in font.ranges(face):
                codes.update((first-1,first,last,last+1))
                for code in range(first,last+1):
                    g=font.lookup(code)
                    if g is not None:codes.add(code);unique.setdefault((g.face,g.index),(code,g))
        found=missing=0
        for code in sorted(codes):
            for i in range(4):original.store(OUTPUT+4*i,4,0x55555555+i)
            result,n=original.invoke(0x18a670,RENDERER,code,OUTPUT);instructions+=n
            record=sentinel();status=d.native_lookup(owned,len(raw),code,record);lookup_cases+=1
            if result==-1:
                assert status==MISSING and list(record)==[0x55555555]*17,(name,hex(code),status);missing+=1;checks+=18
            else:
                assert result==0 and status==OK,(name,hex(code),result,status)
                face=original.load(OUTPUT,4)-FONT;bitmap=original.load(OUTPUT+4,4)-FONT;metrics=original.load(OUTPUT+8,4)-FONT;assert original.load(OUTPUT+12,4)==0
                width,height=struct.unpack_from('<2h',raw,face+0x1c);fmt=struct.unpack_from('<I',raw,face+0x10)[0]&7;bpp=fmt*8 if fmt else 4;stride=(width*height*bpp//8+15)&~15
                index=(bitmap-face-struct.unpack_from('<I',raw,face+0x2c)[0])//stride;palette=face+struct.unpack_from('<I',raw,face+0x54)[0]
                expected=[face,index,bitmap,metrics,palette,stride,width,height,bpp]+[v&MASK for v in struct.unpack_from('<8h',raw,metrics)]
                assert list(record)==expected,(name,hex(code),list(record),expected);found+=1;checks+=18
        print(json.dumps(dict(font=name,lookup_found=found,lookup_missing=missing,unique_uploads=len(unique))),flush=True)
        font_payload=0
        for index,(code,g)in enumerate(unique.values()):
            width,height,payload,n=original_cell(p,raw,g);instructions+=n
            target=(U8*(len(payload)+32))(*([0xa5]*(len(payload)+32)));info=sentinel(3)
            status=d.native_cell(owned,len(raw),code,target,len(payload),info,0)
            assert status==OK and list(info)==[width,height,len(payload)] and bytes(target[:len(payload)])==payload and bytes(target[len(payload):])==b'\xa5'*32,(name,code,status)
            # Exact existing palette, without color or alpha normalization.
            pal=(U8*80)(*([0xa5]*80));assert d.native_palette(owned,len(raw),code,pal,64)==OK
            palette=g.face+struct.unpack_from('<I',raw,g.face+0x54)[0];assert bytes(pal[:64])==raw[palette:palette+64]and bytes(pal[64:])==b'\xa5'*16
            cell_cases+=1;palette_cases+=1;payload_bytes+=len(payload);font_payload+=len(payload);checks+=len(payload)+64+52
            if(index+1)%1000==0:print(json.dumps(dict(font=name,uploads_done=index+1)),flush=True)
        fonts.append(dict(font=name,mapped_codes=found,missing_codes=missing,unique_glyphs=len(unique),source_upload_bytes=font_payload,sha256=sha(path)))
    # Execute original UTF-8 forward/rewind over owned bytes, including invalid
    # prefixes, overlong zero, surrogate values, F7 maximum and rewind over F8.
    utf_cases=rewind_cases=0;m=Original(p)
    strings=[bytes([v])+b'\0'*4 for v in range(256)]
    strings += [s.encode()+b'\0'*4 for s in('Network Settings','Add Setting','Test Connection ','日本語','é','😀')]
    strings += [bytes(v)+b'\0'*4 for v in((0xc0,0x80),(0xe0,0x80,0x80),(0xf0,0x80,0x80,0x80),(0xed,0xa0,0x80),(0xf7,0xbf,0xbf,0xbf),(0x80,0x80,0xf8),(0xf8,0xff))]
    strings += [bytes(rng.randrange(256)for _ in range(12))+b'\0'*4 for _ in range(512)]
    for raw in strings:
        owned=buffer(raw)
        for i,v in enumerate(raw):m.store(TEXT+i,1,v)
        for cursor in range(len(raw)-3):
            m.store(RENDERER+0x38c,4,TEXT);m.store(RENDERER+0x390,4,TEXT+cursor)
            code,n=m.invoke(0x18cb28,RENDERER);instructions+=n;expected_cursor=m.load(RENDERER+0x390,4)-TEXT;result=sentinel(2)
            status=d.native_cursor(owned,len(raw),cursor,0,result);assert status==(END if code==0 else MALFORMED if code==-1 else OK)and list(result)==[code&MASK,expected_cursor],(raw,cursor,code,status,list(result));utf_cases+=1;checks+=3
        for cursor in range(len(raw)+1):
            m.store(RENDERER+0x38c,4,TEXT);m.store(RENDERER+0x390,4,TEXT+cursor)
            code,n=m.invoke(0x18cbc8,RENDERER);instructions+=n;expected_cursor=m.load(RENDERER+0x390,4)-TEXT;result=sentinel(2)
            status=d.native_cursor(owned,len(raw),cursor,1,result);assert status==(ATSTART if code==-1 else OK)and list(result)==[code&MASK,expected_cursor],(raw,cursor,code,status,list(result));rewind_cases+=1;checks+=3
    boundary_cases=boundaries(d);checks+=boundary_cases
    assert all(sha(Path(p))==digest for p,digest in frozen.items())
    dependencies=[Path(mod.__file__).resolve()for mod in list(sys.modules.values())if getattr(mod,'__file__',None)and str(ROOT)in str(Path(mod.__file__).resolve())and str(mod.__file__).endswith('.py')]
    pins=[HERE/'font.hpp',HERE/'font.cpp',HERE/'bridge.cpp',Path(__file__),RECOVERY/'source_evidence.json',RECOVERY/'asset_evidence.json']+dependencies
    report=dict(status='passed',lookup_cases=lookup_cases,source_upload_cases=cell_cases,palette_cases=palette_cases,utf8_forward_cases=utf_cases,utf8_rewind_cases=rewind_cases,authored_boundary_cases=boundary_cases,checks=checks,original_instructions=instructions,compared_upload_bytes=payload_bytes,mismatches=0,frozen_files_preserved=len(frozen),fonts=fonts,inputs={str(p.relative_to(ROOT)):sha(p)for p in dict.fromkeys(pins)},limits='Native C++ lookup/UTF-8/upload bytes compared with original integer instruction paths and exact palette bytes. Authored bounds failures separately labelled. No glyph rendering/GS cache integration, Xbox execution, PS2 emulation or original-screen parity.')
    (HERE/'host/verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2),flush=True)

def boundaries(d):
    raw=(RECOVERY/'assets/JAPANESE.PF').read_bytes();face=struct.unpack_from('<I',raw,0x5c)[0];g=Font(raw).lookup(65);count=0
    edits=[(0,1),(0x58,0xffffffff),(0x5c,0xffffffff),(face+0x30,0),(face+0x34,0xffffffff),(face+0x38,0),(face+0x3c,0xffffffff),(face+0x28,0),(face+0x40,0),(face+0x44,0xffffffff),(face+0x54,0xffffffff)]
    for offset,value in edits:
        bad=bytearray(raw);struct.pack_into('<I',bad,offset,value);owned=buffer(bytes(bad));out=sentinel()
        assert d.native_lookup(owned,len(bad),65,out)==INVALID and list(out)==[0x55555555]*17;count+=1
    owned=buffer(raw)
    assert d.native_alias_checks(owned,len(raw))==3;count+=3
    # A valid non-four-bit lookup has a typed unsupported cell format.
    bad=bytearray(raw);struct.pack_into('<I',bad,face+0x10,9);other=buffer(bytes(bad));target=(U8*2048)(*([0xa5]*2048));info=sentinel(3)
    assert d.native_cell(other,len(bad),65,target,len(target),info,0)==UNSUPPORTED and bytes(target)==b'\xa5'*2048 and list(info)==[0x55555555]*3;count+=1
    # Overflow-sized glyph products are rejected before pointer arithmetic.
    bad=bytearray(raw);struct.pack_into('<I',bad,face+0x10,15);struct.pack_into('<2h',bad,face+0x1c,32767,32767);struct.pack_into('<I',bad,face+0x28,0xffffffff)
    other=buffer(bytes(bad));out=sentinel();assert d.native_lookup(other,len(bad),65,out)==INVALID and list(out)==[0x55555555]*17;count+=1
    bad=bytearray(raw);struct.pack_into('<I',bad,face+0x54,len(bad)-32-face);other=buffer(bytes(bad));pal=(U8*64)(*([0xa5]*64))
    assert d.native_palette(other,len(bad),65,pal,64)==INVALID and bytes(pal)==b'\xa5'*64;count+=1
    for size in(0,4,0x5b):
        out=sentinel();assert d.native_lookup(owned,size,65,out)==OWNED and list(out)==[0x55555555]*17;count+=1
    out=sentinel();assert d.native_lookup(None,len(raw),65,out)==OWNED;count+=1
    if ctypes.sizeof(ctypes.c_size_t)>4:assert d.native_lookup(owned,0x100000000,65,out)==OWNED;count+=1
    width=(g.width+9)&~7;height=(g.height+5)&~3;size=width*height//2
    for capacity,forge,wanted in((size-1,0,SMALL),(size,1,GLYPH),(size,2,GLYPH),(size,3,GLYPH)):
        target=(U8*(size+16))(*([0xa5]*(size+16)));info=sentinel(3)
        assert d.native_cell(owned,len(raw),65,target,capacity,info,forge)==wanted and list(info)==[0x55555555]*3 and bytes(target)==b'\xa5'*(size+16);count+=1
    info=sentinel(3);assert d.native_cell(owned,len(raw),65,None,size,info,0)==OWNED;count+=1
    assert d.native_cell(owned,len(raw),65,owned,size,info,0)==OWNED and owned.raw[:len(raw)]==raw;count+=1
    target=(U8*64)(*([0xa5]*64));assert d.native_palette(owned,len(raw),65,target,63)==SMALL and bytes(target)==b'\xa5'*64;count+=1
    assert d.native_palette(owned,len(raw),65,owned,64)==OWNED and owned.raw[:len(raw)]==raw;count+=1
    # Unowned continuation bytes may never be read. Result object is preserved.
    for text in(b'',b'\xc2',b'\xe2\x82',b'\xf0\x90\x80'):
        b=buffer(text);result=sentinel(2);assert d.native_cursor(b,len(text),0,0,result)==OWNED and list(result)==[123,456];count+=1
    b=buffer(b'abc');result=sentinel(2)
    for cursor,op in((3,0),(4,0),(4,1),(ctypes.c_size_t(-1).value,1)):
        assert d.native_cursor(b,3,cursor,op,result)==OWNED and list(result)==[123,456];count+=1
    return count
if __name__=='__main__':main()
