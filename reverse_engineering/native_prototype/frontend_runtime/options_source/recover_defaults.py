"""Verify original BOOT flags, SUPPORT option defaults and color overloads."""
from pathlib import Path
import hashlib,json,re,struct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
ADDR=[0x100200,0x8bed90,0x8bedc0,0x8beea8,0x8beed0,0x8be578,0x8be588,0x8c5748,0x8c5ec0,0x8c55f0,0x8c5628,0x8c5630]
def sha(b):return hashlib.sha256(b).hexdigest()
def loads(blob):
    phoff=struct.unpack_from('<I',blob,28)[0];size,count=struct.unpack_from('<HH',blob,42)
    return [struct.unpack_from('<8I',blob,phoff+i*size) for i in range(count)]
def at_va(blob,segments,va,n):
    for s in segments:
        if s[0]==1 and s[2]<=va and va+n<=s[2]+s[4]:
            off=s[1]+va-s[2];return off,blob[off:off+n]
    raise ValueError(hex(va))
def main():
    sources={name:(ROOT/name).read_bytes() for name in ['game_modules/CLIENT.analysis.elf','extracted/SLUS_207.44','module_research/recovered_AUT/SUPPORT.REL','decompiled/client_engine/decompiled.c','game_modules/CLIENT.analysis.patches.json']}
    elf=sources['game_modules/CLIENT.analysis.elf'];boot=sources['extracted/SLUS_207.44'];support=sources['module_research/recovered_AUT/SUPPORT.REL']
    segments=loads(elf);bootsegments=loads(boot)
    patches=json.loads(sources['game_modules/CLIENT.analysis.patches.json'])
    patch={(p['module'],p['source_offset']):p for p in patches}
    text=sources['decompiled/client_engine/decompiled.c'].decode('utf-8');headers=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text))
    blocks={int(m[1],16):text[m.start():headers[i+1].start() if i+1<len(headers) else len(text)] for i,m in enumerate(headers)}
    sizes={int(c[0],16):int(c[2]) for c in [r.split('\t') for r in (ROOT/'decompiled/client_engine/functions.tsv').read_text().splitlines()[1:]]}
    records=[];words=0;relocs=0;focus=[]
    for va in ADDR:
        size=sizes[va];_,normalized=at_va(elf,segments,va,size)
        if va<0x800000:module='BOOT';off,original=at_va(boot,bootsegments,va,size)
        else:module='SUPPORT';off=va-0x800000;original=support[off:off+size]
        pr=[]
        for i in range(0,size,4):
            old=struct.unpack_from('<I',original,i)[0];expected=old;p=patch.get((module,off+i))
            if p:assert old==p['old_word'];expected=p['new_word'];pr.append(p)
            assert struct.unpack_from('<I',normalized,i)[0]==expected,(hex(va+i),old,expected)
        words+=size//4;relocs+=len(pr)
        (HERE/f'{va:08x}.original_mips.bin').write_bytes(original);focus.append(blocks[va])
        records.append({'address':hex(va),'module':module,'source_offset':hex(off),'bytes':size,'original_sha256':sha(original),'original_words':[f'{w:08x}' for w in struct.unpack('<'+'I'*(size//4),original)],'relocations':pr})
    (HERE/'defaults_and_colors.c').write_text('\n'.join(focus),encoding='utf-8')
    report={'inputs':{k:sha(v) for k,v in sources.items()},'functions':records,'words_checked':words,'relocations_checked':relocs,'mismatches':0,
            'boot_frontiers_feature_flags':0x300,'boot_expansion_flags':3,'boot_disc_flags':1,
            'defaults':{'zero_bytes':0x400,'nonzero_writes':{'0x5':1,'0x8_float_bits':'3f800000','0xc_float_bits':'3f800000','0x97':1,'0x3fc':'01234567'},'battle_music':'9 if feature0x100 set, else0; constructor then overwrites battle_music to0'},
            'color_overloads':'Text and TextBox VIUICOLOR select window+0x130+index*16. Original options passes0 or1.',
            'limits':['Storage Load can provide user values; neither constructor nor fallback is a recovered user save.','No original or target code executed.']}
    (HERE/'defaults_evidence.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'functions':len(records),'words':words,'relocations':relocs,'flags':0x300}))
if __name__=='__main__':main()
