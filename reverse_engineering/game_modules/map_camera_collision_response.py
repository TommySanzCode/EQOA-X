"""Reproduce bounded original VIWalkCamera collision-response evidence.

Writes only CAMERA_COLLISION_RESPONSE.json and camera_collision_response_focus.c.
Does not execute original code or mutate completed diagnostic milestones.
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
from map_sphere_query import decode as sphere_decode

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ROOTS=[0x816de8,0x816e70,0x83c9b0,0x83ca28,0x83ce88,0x8814f8,0x88cb78,
       0x89e390,0x89e4d8,0x89e668,0x89e6d0,0x89ea58,0x89edf0,
       0x89f390,0x89f3a8,0x89f3b8,0x89f878,0x89fa80,0x89faa0,0x89fc10,0x89fec0,
       0x8a0bd8,0x8a0e00,0x8a10b8,0x8a49a0]
def hx(n):return f'0x{n:08x}'
def sha(b):return hashlib.sha256(b).hexdigest()
def decode(pc,w):
    d=sphere_decode(pc,w)
    if d:return d
    op,rs,rt=w>>26,(w>>21)&31,(w>>16)&31
    if op in (12,13):return dict(op='andi' if op==12 else 'ori',rs=rs,rt=rt,immediate=w&65535)
    if op in (0x37,0x3f):return dict(op='ld' if op==0x37 else 'sd',base=rs,register=rt,offset=struct.unpack('<h',struct.pack('<H',w&65535))[0])
    return None
def main():
    meta=json.loads((HERE/'CLIENT.analysis.json').read_text());elf=Elf(HERE/'CLIENT.analysis.elf')
    assert sha(elf.data)==meta['output_sha256']
    modules={}
    for m in meta['modules']:
        if m['name'] in ('CLIENT','SUPPORT'):
            b=Path(m['input']).read_bytes();assert sha(b)==m['input_sha256'];modules[m['name']]=b
    patches={p['address']:p for p in json.loads((HERE/'CLIENT.analysis.patches.json').read_text())}
    checked,used={},{}
    def word(pc):
        module,base=('SUPPORT',0x800000) if pc>=0x800000 else ('CLIENT',0x400000)
        original=struct.unpack_from('<I',modules[module],pc-base)[0];expected=original
        if pc in patches:
            patch=patches[pc];assert patch['module']==module and patch['old_word']==original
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
                        'instructions':instructions,'warnings':[l for l in blocks[address].splitlines() if 'WARNING:' in l]})
    expected={0x89ee64:0x148300cf,0x89ee74:0x3042000d,0x89ef5c:0x0c22053e,
              0x89f058:0x0c22053e,0x89f0c0:0x0c227f04,0x89f2d8:0x1040001b,
              0x89f318:0x0c22053e,0x89f324:0x0c20f26c,0x89f328:0x03a0282d,
              0x89f338:0xe62001dc}
    for pc,w in expected.items():assert checked[pc]==w,hx(pc)
    move=next(r for r in records if r['address']==hx(0x89edf0))
    assert [c['site'] for c in move['calls'] if c['target']==hx(0x83c9b0)]==[hx(0x89f324)]
    assert not any(c['target'] in (hx(0x83ca20),hx(0x83ca28),hx(0x83ca38),hx(0x89fec0)) for c in move['calls'])
    (HERE/'camera_collision_response_focus.c').write_text('/* STATIC CAMERA RESPONSE FOCUS; not original source or an implementation. */\n'+
                                                         '\n'.join(blocks[a] for a in ROOTS),encoding='utf-8')
    defaults={0x248:1,0x24c:0x3fd70a3d,0x258:0x3c23d70a,0x25c:0x3c23d70a,
              0x260:0x3fc00000,0x264:0x41c80000,0x268:0x3f060a92,0x26c:0x3f860a92,
              0x270:0x3f000000,0x274:0x3f8ccccd,0x278:0x3fd70a3d,0x27c:0,
              0x280:0x40490fdb,0x284:0x41bc0000,0x288:0x40400000}
    # Straight-line constant provenance only: no original instructions executed.
    # The verified initializer builds float bit patterns with LUI/ORI/MTC1 and
    # stores them through its saved this=s0. Stop after its final delay-slot store.
    gpr={0:0};fpr={};default_stores={}
    init=next(r for r in records if r['address']==hx(0x89e390))
    for ins in init['instructions']:
        pc=int(ins['pc'],16)
        if not 0x89e3c4<=pc<=0x89e4a8:continue
        op=ins.get('op')
        if op=='lui':gpr[ins['rt']]=(ins['immediate']&65535)<<16
        elif op=='ori' and ins['rs'] in gpr:gpr[ins['rt']]=gpr[ins['rs']]|ins['immediate']
        elif op=='addiu' and ins['rs'] in gpr:gpr[ins['rt']]=(gpr[ins['rs']]+ins['immediate'])&0xffffffff
        elif op=='mtc1' and ins['rt'] in gpr:fpr[ins['fs']]=gpr[ins['rt']]
        elif op in ('sw','swc1') and ins['base']==16 and ins['offset'] in defaults:
            regs=fpr if op=='swc1' else gpr
            assert regs[ins['register']]==defaults[ins['offset']],hx(pc)
            default_stores[hx(ins['offset'])]={'site':hx(pc),'bits':hx(regs[ins['register']])}
    assert len(default_stores)==len(defaults)
    result={'scope':'Original camera collision-response seam; no camera implementation or runtime',
            'script_sha256':sha(Path(__file__).read_bytes()),'source_elf_sha256':sha(elf.data),
            'original_modules_sha256':{k:sha(b) for k,b in modules.items()},
            'address_model':'Synthetic CLIENT0x400000 / SUPPORT0x800000; subtract module base for REL offset',
            'functions':records,'checked_words':len(checked),'checked_relocations':len(used),'mismatches':0,
            'relocation_checks':list(used.values()),'key_asserted_words':{hx(pc):hx(w) for pc,w in expected.items()},
            'defaults':{hx(offset):{'bits':hx(bits),'value':bits if offset in (0x248,0x27c) else struct.unpack('<f',struct.pack('<I',bits))[0]} for offset,bits in defaults.items()},
            'default_store_provenance':default_stores,
            'hpr_direction':'HPR(h,p,0)=(sin(h)*cos(p),-sin(p),cos(h)*cos(p)); writes implicit a0 destination',
            'response':{'mode_not_3':'optional +0x248 sphere sweep then unconditionally use GetHitPoint center; scene hit status ignored',
                        'mode_3':'probe default pitch, possibly shorten toward0x288, try alternate pitch, then FindOrbitAngle; set transition flags; final position uses current orbit state',
                        'normal_time':'MoveCamera does not call GetHitNormal/GetHitTime/GetHitDistance; only non3 path calls GetHitPoint',
                        'find_orbit':'uses committed anchor0x138 and pitch0x208/distance0x228; first clear of heading, +/-pi/4,+/-pi/2,+/-3pi/4,+pi',
                        'find_best_orbit':'separate helper: first clear else greatest hit distance, strictly greater tie comparison; not called by MoveCamera',
                        'flags':{'0x1':'transition heading toward0x1e8','0x2':'shorten distance toward min0x260',
                                 '0x4':'shorten distance toward threshold0x288','0x8':'transition pitch toward0x1ec'},
                        'mode3_gate':'If current flags &0xd nonzero, skip probes for this call; bit2 alone does not suppress probes'},
            'limits':['Numeric camera mode enum names not recovered; modes labelled by actual values.',
                      'No complete VIWalkControl input/physics/capsule or camera effect reconstruction.',
                      'Unknown scalar0x110 only documented as observed comparison with0.9.',
                      'No original CPU execution, time-step host port, visual/hardware verification, or complete camera behavior claim.']}
    (HERE/'CAMERA_COLLISION_RESPONSE.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'functions':len(records),'words':len(checked),'relocations':len(used),'mismatches':0}))

if __name__=='__main__':main()
