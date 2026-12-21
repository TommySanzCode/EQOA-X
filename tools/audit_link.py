"""Re-derive every import and every linked segment from disc/module inputs.

Independent of the project's linker, its symbol reader and its patch ledger.
The marked UTIL changes are checked against the pre-existing word record.
"""
import collections
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'analysis'
BASES = {'BOOT':0x100000, 'UTIL':0x200000, 'CLIENT':0x400000, 'SUPPORT':0x800000,
         'MCERR':0xa00000, 'SETUP':0xb00000, 'STATION':0xc00000}


def u32(data, off):
    return struct.unpack_from('<I',data,off)[0]


def set32(data, off, value):
    struct.pack_into('<I',data,off,value & 0xffffffff)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def segments(data):
    check(data[:6] == b'\x7fELF\x01\x01' and data[18:20]==b'\x08\0','Expected MIPS ELF32 LE')
    stride,n = struct.unpack_from('<HH',data,42)
    result = {}
    for i in range(n):
        kind,off,va,_,size,memsz,_,_ = struct.unpack_from('<8I',data,u32(data,28)+stride*i)
        if kind == 1:
            check(va not in result and size <= memsz and off+size <= len(data),'Bad PT_LOAD')
            result[va] = data[off:off+size]
    return result


def audit():
    raw = {name:(OUT/f'modules/{name}.REL').read_bytes() for name in BASES if name not in ('BOOT','UTIL')}
    raw['BOOT'] = segments((ROOT/'extracted/SLUS_207.44').read_bytes())[BASES['BOOT']]
    raw['UTIL'] = (ROOT/'extracted/UTIL.REL').read_bytes()
    exports = collections.defaultdict(list)
    tables = {}
    for name,src in raw.items():
        h = 0x4e480 if name=='BOOT' else 0
        bias = BASES[name] if name=='BOOT' else 0
        check(src[h:h+4]==b'SNR1', name+' SNR header')
        rel,nr,sym,ns = struct.unpack_from('<4I',src,h+4)
        symbols = []
        for i in range(ns):
            ptr,value,key,kind = struct.unpack_from('<IIHH',src,sym-bias+12*i)
            start = ptr-bias
            text = src[start:src.index(0,start)].decode('ascii')
            check(kind in (0,1,2,4), 'unknown symbol flags')
            if kind in (0,2):
                value += BASES[name]-bias
            if kind in (2,4):
                exports[text,key].append((name,value))
            symbols.append((text,key,kind,value))
        tables[name] = (rel-bias,nr,sym-bias,symbols)

    first = segments((OUT/'linked.elf').read_bytes())
    final = segments((OUT/'Frontiers.elf').read_bytes())
    check(set(first) == set(final) == set(BASES.values()),'segment addresses')
    report = {}
    ambiguous = []
    for name,src in raw.items():
        base = BASES[name]
        adjust = 0 if name=='BOOT' else base
        bias = base-adjust
        rel,nr,sym,symbols = tables[name]
        dst = bytearray(src)
        providers = collections.Counter()
        values = []
        for i,(text,key,kind,v) in enumerate(symbols):
            if kind==1:
                choices = exports[text,key]
                if len(choices) > 1:
                    check(name=='UTIL' and text in ('__umoddi3','__divdi3'), 'unexpected ambiguity')
                    ambiguous.append(dict(module=name, symbol=text, candidates=choices, chosen='BOOT'))
                    choices = [r for r in choices if r[0]=='BOOT']
                (provider,v), = choices
                providers[provider]+=1
            values.append(v)
            p = sym+12*i
            set32(dst,p,u32(src,p)+adjust)
            set32(dst,p+4,v)
        types = collections.Counter()
        if adjust:
            check(u32(src,36)==0,'unexpected auxiliary pointer table')
            for off in (4,12,20,24,28,32):
                if u32(src,off):
                    set32(dst,off,u32(src,off)+base)
        for pos in range(rel,rel+nr*12,12):
            target,info,add = struct.unpack_from('<III',src,pos)
            index,kind = divmod(info,256)
            site = target-bias
            check(0<=site<=len(src)-4, 'relocation bounds')
            value = (values[index]+add) & 0xffffffff
            types[kind]+=1
            if kind==2:
                set32(dst,site,value)
            elif kind==4:
                check(not value%4 and value < 0x10000000, 'J-type destination')
                set32(dst,site,(u32(src,site)>>26<<26) + value//4)
            elif kind in (5,6):
                # HI16 must compensate for a sign-extended low half.
                low = value & 65535
                high = (value-(low if low<32768 else low-65536)) // 65536
                struct.pack_into('<H',dst,site,(high if kind==5 else low) & 65535)
            else:
                raise ValueError(kind)
            set32(dst,pos,site+base)
        check(dst==first[base],name+' linked segment differs')
        edits = []
        if name=='UTIL':
            path = ROOT/'reverse_engineering/module_research/boot_util_dnas_payload_path_decoded.patches.json'
            edits = json.loads(path.read_text('utf8'))
            for r in edits:
                off = int(r['address'],16)-base
                check(u32(dst,off)==int(r['encoded_word'],16),'unexpected UTIL input')
                set32(dst,off,int(r['decoded_word'],16))
        check(dst==final[base], name+' final segment differs')
        report[name] = dict(base=hex(base), bytes=len(dst), sha256=hashlib.sha256(dst).hexdigest(),
                            symbols=len(values), imports=sum(providers.values()), providers=providers,
                            relocations=nr, kinds=types, transformed_words=len(edits))
    totals = {k:sum(r[k] for r in report.values()) for k in ('bytes','symbols','imports','relocations','transformed_words')}
    return dict(totals=totals, ambiguous=ambiguous, matched_segments=report)


if __name__=='__main__':
    result = audit()
    (OUT/'link_audit.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(result['totals'])
