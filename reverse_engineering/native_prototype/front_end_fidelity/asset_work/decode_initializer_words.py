"""Static constant propagation over initializer instruction words; no execution.

This only recognizes constant address/value stores on a straight lexical scan.
It does not execute branches, call routines, run game code or simulate a state.
"""
from pathlib import Path
import hashlib,json,re,struct
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
raw=(ROOT/'module_research/recovered_AUT/SETUP.REL').read_bytes()
begin=0x5fc8;end=begin+1672
patches=[p for p in json.loads((HERE.parent/'source_work/SETUP.analysis.patches.json').read_text()) if p['module']=='SETUP' and begin<=p['source_offset']<end]
analysis_words={p['source_offset']:p['new_word'] for p in patches}
for p in patches:
    assert struct.unpack_from('<I',raw,p['source_offset'])[0]==p['old_word']
    assert p['type'] in (5,6) and (p['new_word']>>16)==(p['old_word']>>16)
regs=[None]*32;regs[0]=0;fpregs=[None]*32;stores=[];unknown=[]
def sext(v):return v if v<32768 else v-65536
for pc in range(begin,end,4):
    original=struct.unpack_from('<I',raw,pc)[0];w=analysis_words.get(pc,original);op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31;rd=(w>>11)&31;imm=w&65535;f=w&63
    if op==15:regs[rt]=imm<<16
    elif op==13:regs[rt]=None if regs[rs] is None else regs[rs]|imm
    elif op in (9,25):regs[rt]=None if regs[rs] is None else (regs[rs]+sext(imm))&0xffffffff
    elif op==0 and f in (33,45):regs[rd]=None if regs[rs] is None or regs[rt] is None else (regs[rs]+regs[rt])&0xffffffff
    elif op==0 and f==0:regs[rd]=None if regs[rt] is None else (regs[rt]<<((w>>6)&31))&0xffffffff
    elif op==17 and rs==4:fpregs[rd]=regs[rt]
    elif op in (43,57):
        address=None if regs[rs] is None else (regs[rs]+sext(imm))&0xffffffff
        value=regs[rt] if op==43 else fpregs[rt]
        if address is not None and value is not None and 0x490000<=address<0x494000:
            stores.append({'instruction_rel_offset':pc,'original_word':f'{original:08x}','analysis_word':f'{w:08x}','destination_rel_offset':address-0x400000,'value_u32':value})
    elif op in (4,5,6,7,1) or (op==0 and f==8) or op in (30,31,63):pass
    elif w==0:pass
    else:
        unknown.append({'offset':pc,'word':f'{w:08x}','opcode':op,'funct':f})
        if op in (32,33,35,36,37,39):regs[rt]=None
    regs[0]=0
text=(HERE/'00405fc8_animation_init.c').read_text()
expected={int(a,16)-0x400000:int(v,0) for a,v in re.findall(r'DAT_([0-9a-f]{8}) = (0x[0-9a-f]+|[0-9]+);',text)}
seen={s['destination_rel_offset']:s['value_u32'] for s in stores}
missing=[hex(a) for a,v in expected.items() if seen.get(a)!=v]
assert not missing,missing
result={'method':'Lexical constant propagation over literal MIPS arithmetic and stores, independently checked against decompiled literal assignments; loops and control-flow are not executed.',
        'function_rel_offset':begin,'function_size':end-begin,'function_sha256':hashlib.sha256(raw[begin:end]).hexdigest(),
        'literal_assignments_checked':len(expected),'matching_stores':stores,'unmodeled_instructions':unknown,'all_decompiled_literal_assignments_matched':True,
        'analysis_relocations':patches,'relocation_scope':'Address-only HI16/LO16 relocations are reused from the source-agent static linker, with every original instruction checked against original REL and upper instruction bits unchanged. Literal stored values are propagated from original unchanged instructions.'}
(HERE/'initializer_word_proof.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'literal_assignments_checked':len(expected),'matched_stores':len(stores),'unmodeled':unknown}))
