"""Reproduce bounded original collision-query evidence without executing PS2 code.

Writes only COLLISION_QUERY.json and collision_query_focus.c. This is a static
word/relocation and symbol audit, not an emulator or a gameplay implementation.
"""
from pathlib import Path
import csv
import hashlib
import json
import re
import struct
import sys
sys.dont_write_bytecode=True
from map_active_window_frame import Elf

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
DECOMP=ROOT/'decompiled/client_engine'
ROOTS=[0x420a20,0x498d08,0x8142b8,0x8143b0,0x8144c0,0x816c28,
       0x83c740,0x83c7a8,0x83c848,0x83c9b0,0x83ca20,0x83ca28,0x83ca38,0x83cd68,
       0x83ce88,0x8814f8,0x8815a8,0x885c08,0x885d28,
       0x88cb20,0x88cb58,0x88cb78,0x88cb98,0x88e170,
       0x89e6d0,0x89ea58,0x89edf0,0x89fc10,0x89fec0,0x8a0bd8,
       0x8a58f8,0x8a5948,0x8a5bb8,0x8a5e08,0x8a70e8,0x8a7f98,0x8a87b8,0x8a8c48,0x8a8d58,
       0x8ac198,0x8ac1f8,0x8b0908,0x8b0990,0x8b0cc0,0x8b0d60]


def hx(x): return f'0x{x:08x}'
def sha(b): return hashlib.sha256(b).hexdigest()


def decode(pc,w):
    op,rs,rt,rd=(w>>26),(w>>21)&31,(w>>16)&31,(w>>11)&31
    imm=struct.unpack('<h',struct.pack('<H',w&65535))[0]
    if op in (2,3): return dict(op='j' if op==2 else 'jal',target=hx(((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)))
    if op in (4,5): return dict(op='beq' if op==4 else 'bne',rs=rs,rt=rt,target=hx(pc+4+imm*4))
    if op==0 and (w&63) in (8,9): return dict(op='jr' if (w&63)==8 else 'jalr',rs=rs,rd=(w>>11)&31)
    if op==17 and rs==8: return dict(op='bc1t' if rt&1 else 'bc1f',likely=bool(rt&2),target=hx(pc+4+imm*4))
    if op==17 and rs==16 and (w&63)>=48:
        names=['f','un','eq','ueq','olt','ult','ole','ule','sf','ngle','seq','ngl','lt','nge','le','ngt']
        return dict(op='c.'+names[(w&63)-48]+'.s',fs=rd,ft=rt)
    if op in (0x23,0x2b,0x31,0x39):
        return dict(op={0x23:'lw',0x2b:'sw',0x31:'lwc1',0x39:'swc1'}[op],base=rs,register=rt,offset=imm)
    return None


def main():
    meta=json.loads((HERE/'CLIENT.analysis.json').read_text())
    elf=Elf(HERE/'CLIENT.analysis.elf')
    assert sha(elf.data)==meta['output_sha256']
    modules={}
    for m in meta['modules']:
        if m['name'] in ('CLIENT','SUPPORT'):
            data=Path(m['input']).read_bytes();assert sha(data)==m['input_sha256'];modules[m['name']]=data
    patches=json.loads((HERE/'CLIENT.analysis.patches.json').read_text())
    patchmap={p['address']:p for p in patches}
    text=(DECOMP/'decompiled.c').read_text()
    blocks={int(m[1],16):m[0] for m in re.finditer(r'/\* ===== ([0-9a-f]+) .*? ===== \*/.*?(?=/\* ===== |\Z)',text,re.S)}
    with (DECOMP/'functions.tsv').open() as f:
        funcs={int(r['address'],16):r for r in csv.DictReader(f,delimiter='\t')}
    checked,used_patches={},{}
    def word(pc):
        module,base=('SUPPORT',0x800000) if pc>=0x800000 else ('CLIENT',0x400000)
        original=struct.unpack_from('<I',modules[module],pc-base)[0]
        patch=patchmap.get(pc)
        expected=original
        if patch:
            assert patch['module']==module and patch['old_word']==original
            expected=patch['new_word'];used_patches[pc]=patch
        got=elf.word(pc);assert got==expected,hx(pc)
        checked[pc]=got;return got
    records=[]
    for address in sorted(set(ROOTS)):
        row=funcs[address];size=int(row['body_bytes']);assert size%4==0
        raw=[word(pc) for pc in range(address,address+size,4)]
        calls=[]
        for pc in range(address,address+size,4):
            decoded=decode(pc,word(pc))
            if decoded and decoded['op'] in ('jal','j','jalr'):
                target=int(decoded.get('target','0'),16)
                calls.append(dict(site=hx(pc),word=hx(word(pc)),**decoded,name=funcs.get(target,{}).get('name')))
        records.append(dict(address=hx(address),name=row['name'],bytes=size,
                            relocated_bytes_sha256=sha(struct.pack('<'+'I'*len(raw),*raw)),
                            calls=calls,pseudocode_warnings=[l for l in blocks[address].splitlines() if 'WARNING:' in l]))
    predicate_words={
        0x8a8044:0x46080036,0x8a804c:0x45000042,0x8a8078:0x46034034,0x8a8080:0x45000035,
        0x8a80ac:0x46080034,0x8a80b4:0x45000029,0x8a80c8:0x4601a034,0x8a80d0:0x45000021,
        0x8a8140:0xe6140044,0x8a8154:0xae150048,
        0x8a8874:0x4600b834,0x8a887c:0x45010049,0x8a8904:0x4600b834,
        0x8a890c:0x45010025,0x8a898c:0x4600b834,0x8a8994:0x45010004,
    }
    assert all(word(pc)==w for pc,w in predicate_words.items())
    symbols={s['name']:s for s in json.loads((HERE/'SUPPORT.REL.symbols.json').read_text())}
    virtual=[]
    for name,adj,pointer,target in [('_vt$13VISceneFilter',8,12,0x88cb98),
                                    ('_vt$18VIWalkCameraFilter',8,12,0x8a0bd8),
                                    ('_vt$14VISimpleSprite',0x28,0x2c,0x88e170)]:
        table=0x800000+symbols[name]['value'];a=word(table+adj);p=word(table+pointer)
        assert a&65535==0 and p==target
        patch=patchmap[table+pointer];assert patch['type']==2
        virtual.append(dict(symbol=name,table=hx(table),adjustment_offset=adj,this_adjustment=0,
                            pointer_offset=pointer,target=hx(target),relocation=patch))
    detailed=[]
    # The actual return sequence resolves Ghidra's incorrect void annotations;
    # compare/store windows retain operands and branch delay words for review.
    ranges=[(0x8a7f98,0x8a8188),(0x8a87b8,0x8a89c0),(0x88162c,0x881650),
            (0x88e170,0x88e190),(0x83c7e8,0x83c848),(0x8b0990,0x8b0cc0)]
    for start,end in ranges:
        for pc in range(start,end,4):
            w=word(pc);item=dict(pc=hx(pc),word=hx(w));d=decode(pc,w)
            if d:item.update(d)
            if d and d['op'] in ('beq','bne','bc1f','bc1t','j','jal','jr','jalr'):
                item['delay_word']=hx(word(pc+4))
            detailed.append(item)
    focus='/* Selected Ghidra pseudocode; not original or buildable source.\n'
    focus+='   Refer to COLLISION_QUERY.md for repaired return/signature meanings. */\n\n'
    focus+='\n'.join(blocks[a] for a in sorted(set(ROOTS)))
    (HERE/'collision_query_focus.c').write_text(focus,encoding='utf-8')
    result=dict(scope='Static bounded finite-segment collision and camera seam; no PS2 execution',
                address_model='Synthetic CLIENT0x400000, SUPPORT0x800000; subtract base for REL byte offset',
                source_elf_sha256=meta['output_sha256'],script_sha256=sha(Path(__file__).read_bytes()),
                decompiled_sha256=sha(text.encode()),functions=records,
                semantic_predicate_words={hx(pc):hx(w) for pc,w in predicate_words.items()},
                virtual_slots=virtual,selected_instruction_windows=detailed,
                relocation_checks=list(used_patches.values()),
                checked_words=len(checked),checked_relocations=len(used_patches),mismatches=0,
                contract=dict(input='two finite endpoints S,E',direction='D=E-S',initial_t=1,initial_tag=-1,
                              plane='n=normalize((C-B)x(B-A)); d=-dot(n,A)',
                              candidate='dot(n,normalized D)<=0; ds=dot(n,S)+d>0; de=dot(n,E)+d<0',
                              t='ds/(ds-de), accepted only if strictly less than current best',
                              inside='dot(cross(B-A,P-B),n)<=0 for all three cyclic edges; finite inputs only',
                              hit_point='S+tD',hit_distance='t*length(D)',hit_normal='plane normal',
                              tag='sign-extended primitive int16; not a render material index',
                              camera='VICollSphere sweep + VIWalkCameraFilter; finite segment query is not camera-equivalent'),
                ray_fields={'0x00':'start S xyz','0x0c':'end E xyz','0x18':'D=E-S xyz',
                            '0x24':'normalized D xyz','0x30':'length D','0x34':'inverse length or zero',
                            '0x38':'additional direction initially copied from normalized D; not the hit normal',
                            '0x44':'best fractional t','0x48':'primitive signed tag','0x4c':'hit plane normal xyz'},
                key_decisions={'0x008a8044':'ordered normal dot travel <= 0',
                               '0x008a8078':'ordered zero < start signed distance',
                               '0x008a80ac':'ordered end signed distance < zero',
                               '0x008a80c8':'ordered candidate t < current best t',
                               '0x008a8874':'reject edge0 when zero < oriented edge value',
                               '0x008a8904':'reject edge1 when zero < oriented edge value',
                               '0x008a898c':'reject edge2 when zero < oriented edge value'},
                prototype_vectors={'fixture':'LAVASTM room199, original collision order [0,1,2],[2,1,3]',
                                   'interior_downward':{'start':[5460,100,5300],'end':[5460,80,5300],
                                                       'expected_t':0.503125,'normal':[0,1,0],
                                                       'distance':10.0625,'tag':0},
                                   'miss_conventions':['reverse segment: backface',
                                                      'end.y=89.9375: exact-end miss',
                                                      'start.y=89.9375: exact-start miss',
                                                      'zero-length segment: miss',
                                                      'same triangle with best_t=0.503125: equal-hit not replaced'],
                                   'status':'Mathematical acceptance criteria, not executed PS2 reference captures'},
                limitations=['No original CPU/VU execution or numeric equivalence test.',
                             'No general object-transform reconstruction or sphere/edge/vertex response implementation.',
                             'Finite-input scalar contract; NaN/denormal/overflow behavior not reproduced.',
                             'Default VISimpleSprite and base/camera filter tables are verified; other sprite states remain dynamic.'])
    (HERE/'COLLISION_QUERY.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(functions=len(records),words=len(checked),relocations=len(used_patches),mismatches=0)))


if __name__=='__main__':main()
