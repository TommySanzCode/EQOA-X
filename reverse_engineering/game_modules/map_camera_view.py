"""Static heading-prepass/view evidence; only writes CAMERA_VIEW.json and focus C.

No original code, view adapter, host camera state or effects are executed/changed.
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
from map_camera_timestep import decode as previous_decode

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ROOTS=[0x1260c0,0x1270c0,0x12a248,0x12d768,0x816c28,0x816de8,0x816e70,
       0x838af8,0x838cb0,0x838e38,0x8396c8,0x839880,0x839f20,0x83a190,
       0x87e198,0x885418,0x89e390,0x89e6d0,0x89f878]
def hx(n):return f'0x{n:08x}'
def sha(data):return hashlib.sha256(data).hexdigest()
def decode(pc,w):
    d=previous_decode(pc,w)
    if d:return d
    op,rs,rt,rd,fn=w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31,w&63
    imm=struct.unpack('<h',struct.pack('<H',w&65535))[0]
    if op==0 and fn in (0x23,0x26):return {'op':'subu' if fn==0x23 else 'xor','rs':rs,'rt':rt,'rd':rd}
    if op in (10,11):return {'op':'slti' if op==10 else 'sltiu','rs':rs,'rt':rt,'immediate':imm}
    if op==1 and rt in (0,1,2,3):return {'op':['bltz','bgez','bltzl','bgezl'][rt],'rs':rs,'likely':rt>=2,'target':hx(pc+4+imm*4)}
    return None
def main():
    preserved=[HERE/'CAMERA_TIMESTEP.md',HERE/'CAMERA_TIMESTEP.json',HERE/'CAMERA_COLLISION_RESPONSE.md',
               ROOT/'native_prototype/camera_dynamics/camera_physics.hpp',ROOT/'native_prototype/camera_dynamics/timing_plan.hpp']
    before={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in preserved}
    meta=json.loads((HERE/'CLIENT.analysis.json').read_text());elf=Elf(HERE/'CLIENT.analysis.elf')
    assert sha(elf.data)==meta['output_sha256']
    modules={};boot=None
    for m in meta['modules']:
        if m['name'] in ('BOOT','CLIENT','SUPPORT'):
            b=Path(m['input']).read_bytes();assert sha(b)==m['input_sha256'];modules[m['name']]=b
            if m['name']=='BOOT':boot=Elf(Path(m['input']))
    patches={p['address']:p for p in json.loads((HERE/'CLIENT.analysis.patches.json').read_text())}
    checked,used={},{ }
    def word(pc):
        if pc<0x400000:module='BOOT';original=boot.word(pc)
        else:
            module,base=('SUPPORT',0x800000) if pc>=0x800000 else ('CLIENT',0x400000)
            original=struct.unpack_from('<I',modules[module],pc-base)[0]
        expected=original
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
            w=word(pc);d=decode(pc,w);ins={'pc':hx(pc),'word':hx(w)}
            if d:ins.update(d)
            instructions.append(ins)
            if d and d['op']=='jal':
                target=int(d['target'],16);calls.append({'site':hx(pc),'target':hx(target),'name':funcs.get(target,{}).get('name'),'word':hx(w)})
        records.append({'address':hx(address),'name':funcs[address]['name'],'bytes':count,'instructions':instructions,'calls':calls,
                        'warnings':[line for line in blocks[address].splitlines() if 'WARNING:' in line],
                        'relocated_bytes_sha256':sha(b''.join(struct.pack('<I',checked[pc]) for pc in range(address,address+count,4)))})
    key_words={
        0x89e70c:0x0c22842e,0x89e71c:0x5462001b,0x89e740:0x262501ac,
        0x89e758:0x46020001,0x89e778:0xafa00004,0x89e77c:0x46001081,0x89e780:0x0c205b9c,
        0x816e9c:0x0c049c30,0x816ea0:0xc62d0008,0x816ea4:0xe6000000,
        0x816ebc:0x460c0004,0x816ec0:0x46000032,0x816ec8:0x45030004,
        0x816ed0:0x0c049e0c,0x816edc:0x0c049c30,0x816ee4:0x46000007,0x816ef8:0xae400000,
        0x1270e8:0x8c50ece0,0x1270f0:0x12030035,0x12711c:0x4600a832,0x12712c:0x4600a032,
        0x127164:0xffa20018,0x12717c:0x0c04b5da,0x127194:0x24030021,
        0x12a40c:0x34210fda,0x12a420:0x34210fda,0x12a4d8:0x34212168,
        0x89f8d0:0xc601024c,0x89f8f0:0x46010000,0x89f8fc:0x0c205b7a,
        0x89f940:0x0c205b7a,0x89f97c:0xc6010104,0x89f980:0xc6050278,
        0x89f998:0x46010040,0x89f9a4:0x46050840,0x89f9b8:0x46000841,
        0x89fa0c:0x0c20e864,0x89fa14:0x12a0000b,0x89fa1c:0x0c21f866,
        0x89fa20:0x03a0282d,0x89fa24:0x8e654ba0,0x89fa34:0x0c20e38e,0x89fa4c:0x0c20e32c,
    }
    for pc,w in key_words.items():assert checked[pc]==w,hx(pc)
    fdlib=word(0x15ece0);assert fdlib==1
    constants={hx(pc):{'bits':hx(word(pc)),'float32':struct.unpack('<f',struct.pack('<I',checked[pc]))[0]}
               for pc in range(0x15dcc0,0x15dd0c,4)}
    # These tables are original math-helper coefficients, retained for provenance only.
    result={
        'scope':'Static finite heading prepass and final view-selection boundary; no view adapter, host or original execution',
        'script_sha256':sha(Path(__file__).read_bytes()),'source_elf_sha256':sha(elf.data),
        'original_modules_sha256':{name:sha(b) for name,b in modules.items()},
        'address_model':'BOOT uses original ELF PT_LOAD mapping; CLIENT0x400000 and SUPPORT0x800000 use recovered REL offsets',
        'functions':records,'checked_words':len(checked),'instruction_words':sum(r['bytes']//4 for r in records),
        'checked_relocations':len(used),'mismatches':0,'relocation_checks':list(used.values()),
        'key_asserted_words':{hx(pc):hx(w) for pc,w in key_words.items()},
        'math_data':{'fdlib_version':{'address':'0x0015ece0','initial_word':hx(fdlib),'runtime_mutability':'No proof this exported global remains unchanged at runtime'},
                     'atanf_coefficients':constants},
        'prepass':{'mode_gate':'mode3 only, once after inherited WalkControl::Process and before effects/time loop',
                   'input':'(currentCameraPosition.x-currentWalkAnchor.x,+0,currentCameraPosition.z-currentWalkAnchor.z)',
                   'output':'current heading1AC=atan2f(dx,dz); temporary pitch/third-angle results discarded; no committed heading write',
                   'zero_horizontal':'No camera-specific previous-heading fallback; original atan2f wrapper with captured fdlib1/matherr0 requests +0 and errno33 for zero/zero'},
        'inverse_hpr':{'heading':'atan2f(x,z)','pitch':'-atan2f(y,sqrt(x*x+z*z))','third':'positive zero',
                       'square_root':'R5900 sqrt.S reads ft12 at816ebc; self-equality branch bypasses fallback only for ordered result; removed Ghidra block retained in raw proof',
                       'atan_quadrants':'m=sign(first_argument)|2*sign(second_argument); principal atan ratio combined with pi_hi0x40490fda and pi_lo0x34222168',
                       'axis_pi':'atan2f(+0,negative nonzero)=0x40490fda; -0 yields0xc0490fda in selected core; differs from physics pi0x40490fdb'},
        'view_modes':{
            '0':{'origin':'currentAnchor+(0,field24C,0)','direction':'HPR(walkHeadingBC,walkPitchC0,0)'},
            '2':{'origin':'currentCameraPosition1DC','direction':'HPR(walkHeadingBC,walkPitchC0,0)'},
            '1_and_3':{'origin':'currentCameraPosition1DC','direction':'(anchorX-eyeX,((anchorY+field104)+field278)-eyeY,anchorZ-eyeZ)'},
            'other':'base origin and direction remain initialized zero; this is not a useful validated camera mode'},
        'effect_and_far_order':[
            'Form base origin and direction in stack0/10.',
            'Copy to distinct effected origin/direction stack20/30; Apply once.',
            'If supplied SetCamera integer is zero: VICamera operator838cb0 uses effected vectors and retained projection.',
            'Otherwise: CalcFarPlane receives BASE origin stack0, then operator838e38 receives raster scene4BA0, effected vectors and computed far.',
            'Far overload rebuilds projection using existing camera FOV14/aspect18/near0 and new far; computed profile near value is not selected here.'],
        'axes':{'forward':'normalize(direction), stored VICamera+8',
                'first':'normalize(cross(forward,worldY)); if zero use normalize(cross(forward,worldX))',
                'second':'cross(first,forward), no extra normalization',
                'zero_direction':'Both attempts stay zero; no previous-axis fallback or explicit rejection in selected CalcAxes',
                'matrix30':'rows [first.x,second.x,forward.x,0], [first.y,second.y,forward.y,0], [first.z,second.z,forward.z,0], [-dot(origin,first),-dot(origin,second),-dot(origin,forward),1]'},
        'far_plane':'CalcProfileBlend(world=scene+4,baseOrigin) supplies4indices/4weights; CalcTimeOfDayClipPlanes computes ordered4-term sums from scene+index*0x28+0x5c/0x60; returns far sum',
        'limits':['Atanf polynomial, float exception behavior and original runtime math are not implemented or numerically validated.',
                  'Effects manual/quaternion interpolation and table-driven shake remain dependencies; Apply can advance shake counter per view call.',
                  'World profile lookup, matrix inversion/multiplication, raster projection upload/frustum and native-view equivalence are not verified by this bounded adapter boundary.',
                  'No existing host sequence or its injected prepass/effects boundary was changed.'],
        'preserved_prior_artifacts_sha256':before}
    for p in preserved:assert sha(p.read_bytes())==before[str(p.relative_to(ROOT))]
    (HERE/'camera_view_focus.c').write_text('/* STATIC CAMERA VIEW FOCUS; not original source or a runtime implementation. */\n'+ '\n'.join(blocks[a] for a in ROOTS),encoding='utf-8')
    (HERE/'CAMERA_VIEW.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({key:result[key] for key in ('instruction_words','checked_words','checked_relocations','mismatches')}|{'functions':len(records)}))

if __name__=='__main__':main()
