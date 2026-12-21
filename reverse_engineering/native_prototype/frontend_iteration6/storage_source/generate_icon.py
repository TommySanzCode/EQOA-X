"""Generate Frontiers icon.sys from its original constructor and title tables."""
import hashlib, importlib.util, json, struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
MASK=(1<<64)-1

def s32(n):
    n&=0xffffffff
    return n if n<0x80000000 else n-0x100000000

def constructor(elf, at):
    # Bounded R5900 interpretation, with only the imported memset call supplied.
    r=[0]*32; f=[0]*32; mem={}; writes=set(); instructions=0
    r[4]=0x20000;r[29]=0x40000;r[31]=0x1000
    def put(addr,value,n):
        for i in range(n):mem[addr+i]=(value>>(i*8))&255;writes.add(addr+i)
    def get(addr,n):return sum(mem.get(addr+i,0)<<(8*i) for i in range(n))
    def plain(word):
        nonlocal instructions
        instructions+=1
        op=word>>26;rs=(word>>21)&31;rt=(word>>16)&31;rd=(word>>11)&31;fn=word&63
        imm=word&65535;imm=imm if imm<32768 else imm-65536
        addr=(r[rs]+imm)&MASK
        if word==0:pass
        elif op==0 and fn==0x2d:r[rd]=(r[rs]+r[rt])&MASK
        elif op==9:r[rt]=s32(r[rs]+imm)&MASK
        elif op==15:r[rt]=s32((word&65535)<<16)&MASK
        elif op==13:r[rt]=r[rs]|(word&65535)
        elif op==0x2b:put(addr,r[rt],4)
        elif op==0x29:put(addr,r[rt],2)
        elif op==0x1f:put(addr,r[rt],16)  # SQ (lower64 used here)
        elif op==0x1e:r[rt]=get(addr,16) # LQ
        elif op in(0x1a,0x1b):
            assert addr%8==(7 if op==0x1a else 0)
            r[rt]=get(addr&~7,8)
        elif op in(0x2c,0x2d):
            assert addr%8==(7 if op==0x2c else 0)
            put(addr&~7,r[rt],8)
        elif op==0x11 and rs==4:f[rd]=r[rt]&0xffffffff
        elif op==0x39:put(addr,f[rt],4)
        else:raise AssertionError(hex(word))
        r[0]=0
    pc=0x805440
    while pc!=0x1000:
        assert 0x805440<=pc<0x805654 and instructions<300
        word=struct.unpack('<I',at(pc,4))[0];op=word>>26
        if op==5:
            instructions+=1
            take=r[(word>>21)&31]!=r[(word>>16)&31]
            imm=word&65535;imm=imm if imm<32768 else imm-65536
            plain(struct.unpack('<I',at(pc+4,4))[0]);pc=pc+4+imm*4 if take else pc+8
        elif op==3:
            instructions+=1;target=(word&0x3ffffff)<<2
            assert target==0x130b70
            r[31]=pc+8;plain(struct.unpack('<I',at(pc+4,4))[0])
            for i in range(r[6]):put(r[4]+i,r[5],1)
            r[2]=r[4];pc+=8
        elif op==0 and word&63==8:
            instructions+=1;target=r[(word>>21)&31]
            plain(struct.unpack('<I',at(pc+4,4))[0]);pc=target
        else:plain(word);pc+=4
    assert all(0x20000+i in writes for i in range(0x3c4))
    return bytearray(get(0x20000+i,1) for i in range(0x3c4)),instructions

def main():
    evidence=json.loads((HERE/'source_evidence.json').read_text())
    spec=importlib.util.spec_from_file_location('elf_tools',ROOT/'native_prototype/frontend_runtime/options_source/recover_defaults.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    elf=(ROOT/'game_modules/CLIENT.analysis.elf').read_bytes()
    assert hashlib.sha256(elf).hexdigest()==evidence['inputs']['game_modules/CLIENT.analysis.elf']
    segments=mod.loads(elf)
    def at(a,n):return mod.at_va(elf,segments,a,n)[1]
    support=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes()
    assert hashlib.sha256(support).hexdigest()==evidence['inputs']['module_research/recovered_AUT/SUPPORT.REL']
    record=next(r for r in evidence['functions'] if r['address']=='0x805440')
    original=support[0x5440:0x5440+record['bytes']]
    assert hashlib.sha256(original).hexdigest()==record['sha256']
    relocated=bytearray(original)
    for patch in record['relocations']:
        offset=patch['source_offset']-0x5440
        assert struct.unpack_from('<I',original,offset)[0]==patch['old_word']
        struct.pack_into('<I',relocated,offset,patch['new_word'])
    assert relocated==at(0x805440,len(original))
    table=support[0xfc838:0xfc8cc]
    assert table==at(0x8fc838,len(table))
    def sjis(c):
        group=0
        if 0x20<=c<=0x2f:index=c-0x20
        elif 0x30<=c<=0x39:group=1;index=0
        elif 0x3a<=c<=0x40:index=c-0x2a
        elif 0x41<=c<=0x5a:group=1;index=1
        elif 0x5b<=c<=0x60:index=c-0x44
        elif 0x61<=c<=0x7a:group=1;index=2
        elif 0x7b<=c<=0x7e:index=c-0x5e
        else:return 0
        if group:
            value,start=struct.unpack_from('<HH',support,0xfc8c0+index*4)
            return (value+c-start)&65535
        return struct.unpack_from('<H',support,0xfc838+index*4)[0]
    icon,instructions=constructor(elf,at)
    boot=(ROOT/'extracted/SLUS_207.44').read_bytes()
    assert hashlib.sha256(boot).hexdigest()==evidence['inputs']['extracted/SLUS_207.44']
    title=evidence['frontiers']['title'];assert title.count('\n')==1 and title.index('\n')<=16 and len(title)<=33
    assert boot.count(title.encode()+b'\0')==1
    raw_title=title.replace('\n','').encode('ascii')
    encoded=b''.join(struct.pack('>H',sjis(c)) for c in raw_title)+b'\0\0'
    icon[0xc0:0xc0+len(encoded)]=encoded
    struct.pack_into('<H',icon,6,title.index('\n')*2)
    for offset in(0x104,0x144,0x184):icon[offset:offset+11]=b'static.ico\0'
    (HERE/'original_icon_sys.bin').write_bytes(icon)
    model=(HERE/'original_static.ico.bin').read_bytes()
    assert hashlib.sha256(model).hexdigest()==evidence['icon']['sha256']
    assert model==support[0xe4f38:0xe4f38+0x17898]
    generated=HERE.parent/'native/generated';generated.mkdir(exist_ok=True)
    text=['// Generated from recovered SUPPORT; see storage_source/icon_generation.json.','#pragma once','#include <cstdint>','namespace eqoa_frontend { namespace preparation_assets {']
    for name,data in [('icon_sys',icon),('static_icon',model)]:
        text.append(f'inline constexpr std::uint8_t {name}[{len(data)}]={{')
        for i in range(0,len(data),24):text.append(','.join(f'0x{x:02x}' for x in data[i:i+24])+',')
        text.append('};')
    text.append('}}')
    (generated/'preparation_assets.hpp').write_text('\n'.join(text)+'\n')
    report={'icon_sys_sha256':hashlib.sha256(icon).hexdigest(),'icon_sys_bytes':len(icon),'static_icon_sha256':hashlib.sha256(model).hexdigest(),'static_icon_bytes':len(model),'title':title,'title_encoded_hex':encoded.hex(),'title_line_break_bytes':title.index('\n')*2,'ascii_table_sha256':hashlib.sha256(table).hexdigest(),'original_constructor_instructions_interpreted':instructions,'constructor_all_serialized_bytes_written':True,'title_translation':'source table and original SetTitle/AsciiString2Sjis contract','original_ps2_execution':False,'real_storage_written':False}
    (HERE/'icon_generation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
