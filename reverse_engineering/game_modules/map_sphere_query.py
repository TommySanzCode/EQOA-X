"""Static evidence for the bounded original swept-sphere/triangle path.

Never executes original code. Writes only SPHERE_QUERY.json and sphere_query_focus.c.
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
from map_collision_query import decode as base_decode

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ROOTS=[0x8144c0,0x816bd8,0x816c28,0x83c9b0,0x83ca20,0x83ca28,0x83ca38,
       0x83ce60,0x83ce88,0x83cf30,0x83d0f8,0x8814f8,0x89edf0,0x89fc10,0x89fec0,
       0x8a5978,0x8a5d90,0x8a6588,0x8a7540,0x8a77f8,0x8a7d30,0x8a87b8,0x8a89c0,0x8a8b18]
def hx(n):return f'0x{n:08x}'
def sha(b):return hashlib.sha256(b).hexdigest()
def decode(pc,w):
    d=base_decode(pc,w)
    if d:return d
    op,rs,rt,rd,fd=(w>>26),(w>>21)&31,(w>>16)&31,(w>>11)&31,(w>>6)&31
    imm=struct.unpack('<h',struct.pack('<H',w&65535))[0]
    if op==17 and rs==16 and (w&63) in range(8):
        d=dict(op=['add.s','sub.s','mul.s','div.s','sqrt.s','abs.s','mov.s','neg.s'][w&63],fd=fd,fs=rd,ft=rt)
        # R5900 sqrt.S uses ft, unlike the ordinary MIPS fs source. Other unary
        # arithmetic here uses fs. Keep raw fields and state the semantic source.
        if (w&63)==4:d.update(source=rt,source_field='ft')
        elif (w&63)>=5:d.update(source=rd,source_field='fs')
        return d
    if op==17 and rs in (0,4):return dict(op='mfc1' if rs==0 else 'mtc1',rt=rt,fs=rd)
    if op==0 and (w&63) in (0x21,0x25,0x2d):return dict(op={0x21:'addu',0x25:'or',0x2d:'daddu'}[w&63],rd=rd,rs=rs,rt=rt)
    if op in (9,15):return dict(op='addiu' if op==9 else 'lui',rt=rt,rs=rs,immediate=imm)
    if op in (0x20,0x21,0x24,0x25,0x29):return dict(op={0x20:'lb',0x21:'lh',0x24:'lbu',0x25:'lhu',0x29:'sh'}[op],base=rs,register=rt,offset=imm)
    return None

def main():
    assert decode(0,0x460c0204)['source']==12 and decode(0,0x460c0204)['fd']==8
    meta=json.loads((HERE/'CLIENT.analysis.json').read_text())
    elf=Elf(HERE/'CLIENT.analysis.elf');assert sha(elf.data)==meta['output_sha256']
    modules={}
    for m in meta['modules']:
        if m['name'] in ('CLIENT','SUPPORT'):
            data=Path(m['input']).read_bytes();assert sha(data)==m['input_sha256'];modules[m['name']]=data
    patches={p['address']:p for p in json.loads((HERE/'CLIENT.analysis.patches.json').read_text())}
    checked,used={},{}
    def word(pc):
        module,base=('SUPPORT',0x800000) if pc>=0x800000 else ('CLIENT',0x400000)
        original=struct.unpack_from('<I',modules[module],pc-base)[0];patch=patches.get(pc)
        expected=original
        if patch:
            assert patch['module']==module and patch['old_word']==original
            expected=patch['new_word'];used[pc]=patch
        got=elf.word(pc);assert got==expected,hx(pc);checked[pc]=got;return got
    text=(ROOT/'decompiled/client_engine/decompiled.c').read_text()
    blocks={int(m[1],16):m[0] for m in re.finditer(r'/\* ===== ([0-9a-f]+) .*? ===== \*/.*?(?=/\* ===== |\Z)',text,re.S)}
    with (ROOT/'decompiled/client_engine/functions.tsv').open() as f:
        funcs={int(r['address'],16):r for r in csv.DictReader(f,delimiter='\t')}
    records=[]
    for address in ROOTS:
        count=int(funcs[address]['body_bytes']);assert count%4==0
        instructions=[];calls=[]
        for pc in range(address,address+count,4):
            w=word(pc);d=decode(pc,w);item={'pc':hx(pc),'word':hx(w)}
            if d:item.update(d)
            instructions.append(item)
            if d and d['op']=='jal':
                target=int(d['target'],16)
                calls.append({'site':hx(pc),'target':hx(target),'name':funcs.get(target,{}).get('name'),'word':hx(w)})
        records.append({'address':hx(address),'name':funcs[address]['name'],'bytes':count,'calls':calls,
                        'instructions':instructions,'warnings':[l for l in blocks[address].splitlines() if 'WARNING:' in l],
                        'relocated_bytes_sha256':sha(b''.join(struct.pack('<I',checked[p]) for p in range(address,address+count,4)))})
    (HERE/'sphere_query_focus.c').write_text('/* STATIC FOCUS ONLY; synthetic addresses, no original execution. */\n\n'+
                                           '\n'.join(blocks[a] for a in ROOTS),encoding='utf-8')
    key_words={0x8a75ec:0x460c0036,0x8a7620:0x46046034,0x8a765c:0x460c0034,
               0x8a7668:0x46062101,0x8a7688:0x4601a034,0x8a76fc:0x46043001,
               0x8a7700:0x46006506,0x8a7758:0xe6340044,0x8a7770:0xae300048,
               0x8a7a38:0x4614b034,0x8a7afc:0x4616a034,0x8a7b1c:0x4601a034,
               0x8a7bb0:0x4600b034,0x8a7be4:0x46160034,0x8a7db0:0x4615a034,
               0x8a7de8:0x460ca834,0x8a7e28:0x46020034,0x8a7e38:0x4600a834,
               0x8a6738:0x80620006,0x8a67bc:0x80a20006,0x8a6888:0x82020006}
    for pc,w in key_words.items():assert checked[pc]==w,(hx(pc),hx(checked[pc]))
    isa=ROOT/'vendor/ghidra_12.1.3_PUBLIC/Ghidra/Extensions/ghidra-emotionengine-reloaded/data/languages/cop1.sinc'
    assert ':sqrt.S fd, ft' in isa.read_text()
    result={'scope':'Swept sphere versus triangle/edge/vertex, finite positive radius; static evidence only',
            'address_model':'CLIENT0x400000 SUPPORT0x800000; module base plus recovered REL byte offset',
            'script_sha256':sha(Path(__file__).read_bytes()),'source_elf_sha256':sha(elf.data),
            'original_modules_sha256':{k:sha(v) for k,v in modules.items()},
            'decompiled_sha256':sha(text.encode()),'functions':records,
            'checked_words':len(checked),'checked_relocations':len(used),'mismatches':0,
            'key_semantic_words':{hx(pc):hx(w) for pc,w in key_words.items()},
            'r5900_sqrt_operand_evidence':{'path':str(isa),'sha256':sha(isa.read_bytes()),
                                           'line':197,'rule':'sqrt.S fd, ft; fd=sqrt(ft)'},
            'relocation_checks':list(used.values()),
            'contract':{'state':'Ray fields plus radius0x58 and inverseRadius0x5c; best_t0x44, tag0x48, normal0x4c',
                        'triangle_root':'0x008a7540','edge_leaf':'0x008a77f8','vertex_leaf':'0x008a7d30',
                        'outer_gate':'valid original plane; dot(n,normalizedD)<=0; ds>0; de-radius<0',
                        'face':'q0=ds-radius, q1=de-radius; if unequal candidate=q0/(q0-q1); compare to best before clamping',
                        'face_nonpositive_t_point':'candidate clamped0; P=S-n*(radius-q0), exactly as stored arithmetic',
                        'edge_order':'A->B, B->C, C->A; each edge leaf may test its first endpoint',
                        'tag':'Only face triangle acceptance writes supplied primitive tag; edge/vertex leave previous tag unchanged',
                        'point':'Inherited GetHitPoint is sphere center S+tD, not contact surface point',
                        'flora_type':'No byte7 FloraType consumption in sphere format3 buffer0x008a6588'},
            'edge_contract':{'notation':'u=normalizedD; v=B-A; k=normalize(cross(u,v)); m=S-A; r=radius',
                             'parallel':'If squared length of cross(u,v) is not positive, test first endpoint A only',
                             'strip_gate':'delta=dot(k,S)-dot(k,A); require -r<delta<r, otherwise return miss without endpoint test',
                             'line_approach':'tau=-dot(cross(m,v),k)/length(cross(u,v)); require tau>0 for edge interior candidate',
                             'entry':'e=normalize(v); h=cross(k,e); ell=tau+sqrt(r*r-delta*delta)/dot(u,h)',
                             'time':'t=max(ell,0)/L; require t<best before considering the edge-interior candidate',
                             'interior':'C=S+tD; require dot(C,e)-dot(A,e)>0 and dot(C,e)-dot(B,e)<0',
                             'normal':'w=(C-A)-e*dot(C-A,e); normalize(w) if ell<0, otherwise w/r',
                             'endpoint':'Within the delta gate, always test endpoint A after interior processing, even if it already hit',
                             'tag':'Not written'},
            'vertex_contract':{'notation':'w=S-V; u=normalizedD; b=dot(w,u)',
                               'gate':'b<0 and discriminant=b*b-(dot(w,w)-r*r)>0',
                               'entry':'ell=-(b+sqrt(discriminant)); raw_t=ell/L; require raw_t<best BEFORE zero clamp',
                               'positive':'best=raw_t; normal=(S+u*ell-V)/r',
                               'nonpositive':'best=0; normal=normalize(S-V)',
                               'tag':'Not written'},
            'zero_time_ties':'Face/vertex compare negative raw t before clamp and can overwrite best0; edge clamps before comparison',
            'limits':['No PS2 execution, host sphere solver, numerical equivalence or camera/gameplay implementation.',
                      'Matrix radius scaling and capsule/actor solver branches remain outside the bounded triangle contract.',
                      'Initial overlap/tangency follows original gated branches; not a general depenetration solver.']}
    (HERE/'SPHERE_QUERY.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'functions':len(records),'words':len(checked),'relocations':len(used),'mismatches':0}))

if __name__=='__main__':main()
