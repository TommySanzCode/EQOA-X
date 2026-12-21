"""Reproduce a bounded original walk/actor seam from read-only recovered binaries.

Writes only WALK_NEXT_BOUNDARY.json and walk_next_boundary_focus.c. This does not
execute original instructions, implement walking, or change existing host work.
"""
from pathlib import Path
import csv
import hashlib
import json
import re
import struct
import sys
sys.dont_write_bytecode = True
from map_active_window_frame import Elf
from map_camera_view import decode as previous_decode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ROOTS = [0x816c28,0x816de8,0x83c7a8,0x83c9b0,0x83ca20,0x83ca38,0x83ca40,0x83cd68,
         0x8407e0,0x880668,0x8814f8,0x881710,0x882ae0,0x885a70,0x885b90,
         0x88cb20,0x88cb78,0x88cb98,0x88e150,0x88f048,
         0x8a10b8,0x8a1258,0x8a2498,0x8a2a78,0x8a3328,0x8a3478,
         0x8a3738,0x8a39a0,0x8a3b20,0x8a3c10,0x8a3d88,0x8a3f00,
         0x8a48f8,0x8a49a0,0x8a4ad8,0x8a5aa0,0x8a8408,
         0x8abdc8,0x8abe28,0x8ad578,0x8b0390,0x8b0418,0x8b0768,0x8b0808]

def hx(n): return f'0x{n:08x}'
def sha(b): return hashlib.sha256(b).hexdigest()
def decode(pc,w):
    d = previous_decode(pc,w)
    if d: return d
    if w>>26 == 14: return {'op':'xori','rs':(w>>21)&31,'rt':(w>>16)&31,'immediate':w&65535}
    return None

def main():
    preserved = [HERE/'CAMERA_VIEW.md',HERE/'CAMERA_VIEW.json',HERE/'CAMERA_TIMESTEP.md',
        HERE/'CAMERA_COLLISION_RESPONSE.md',HERE/'SPHERE_QUERY.md',
        ROOT/'native_prototype/camera_dynamics/camera_physics.hpp',
        ROOT/'native_prototype/camera_dynamics/timing_plan.hpp']
    before = {str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in preserved}
    meta = json.loads((HERE/'CLIENT.analysis.json').read_text())
    elf = Elf(HERE/'CLIENT.analysis.elf')
    assert sha(elf.data)==meta['output_sha256']
    module = next(m for m in meta['modules'] if m['name']=='SUPPORT')
    original = Path(module['input']).read_bytes()
    assert sha(original)==module['input_sha256']
    patches = {p['address']:p for p in json.loads((HERE/'CLIENT.analysis.patches.json').read_text())}
    checked,used = {},{}
    def word(pc):
        old = struct.unpack_from('<I',original,pc-0x800000)[0]
        expected = old
        if pc in patches:
            p = patches[pc]
            assert p['module']=='SUPPORT' and p['old_word']==old
            expected = p['new_word']; used[pc]=p
        actual = elf.word(pc)
        assert actual==expected,hx(pc)
        checked[pc]=actual
        return actual
    text = (ROOT/'decompiled/client_engine/decompiled.c').read_text()
    blocks = {int(m[1],16):m[0] for m in re.finditer(r'/\* ===== ([0-9a-f]+) .*? ===== \*/.*?(?=/\* ===== |\Z)',text,re.S)}
    with (ROOT/'decompiled/client_engine/functions.tsv').open() as f:
        funcs = {int(r['address'],16):r for r in csv.DictReader(f,delimiter='\t')}
    records = []
    for address in ROOTS:
        size = int(funcs[address]['body_bytes']); assert size%4==0
        instructions,calls,indirect = [],[],[]
        for pc in range(address,address+size,4):
            w = word(pc); d = decode(pc,w); ins = {'pc':hx(pc),'word':hx(w)}
            if d: ins.update(d)
            instructions.append(ins)
            if d and d['op']=='jal':
                target = int(d['target'],16)
                calls.append({'site':hx(pc),'target':hx(target),'name':funcs.get(target,{}).get('name'),'word':hx(w)})
            if d and d['op']=='jalr': indirect.append(ins)
        records.append({'address':hx(address),'name':funcs[address]['name'],'bytes':size,
            'instructions':instructions,'calls':calls,'indirect_calls':indirect,
            'warnings':[line for line in blocks[address].splitlines() if 'WARNING:' in line],
            'relocated_bytes_sha256':sha(b''.join(struct.pack('<I',checked[pc]) for pc in range(address,address+size,4)))})
    key_words = {
        0x8a1188:0x0c228926,0x8a1194:0x0c228ec8,0x8a11a4:0x0c228a9e,
        0x8a11ac:0x0c228cca,0x8a11b8:0x0c228d1e,0x8a11c8:0x0c229268,
        0x8a11cc:0x260500a8,0x8a2614:0x8e030060,0x8a2688:0x4615ad02,
        0x8a26a0:0x4606a102,0x8a26ac:0x4606a942,0x8a26b8:0x46040842,
        0x8a2928:0x46051034,0x8a2948:0x46022834,0x8a295c:0xae0000ec,
        0x8a2978:0x8e030180,0x8a298c:0xc6000148,
        0x8a3b34:0x3421b8c2,0x8a3bac:0x46011881,0x8a3bc8:0x460c0302,
        0x8a3bcc:0x460c1036,0x8a3bd4:0x4503000c,0x8a3bdc:0xc4800148,
        0x8a3be8:0x46026036,0x8a3bf0:0x45020003,0x8a3bf4:0xc4800148,
        0x8a3c00:0x460c0001,0x8a334c:0x26120074,0x8a3360:0x2613008c,
        0x8a3364:0x0c205b7a,0x8a3378:0x0c205b7a,0x8a3414:0x46000847,
        0x8a3434:0x46030842,0x8a343c:0x46000840,
        0x8a2cf0:0x04400180,0x8a2cf8:0x8e050064,0x8a2d14:0x1040006b,
        0x8a2dd8:0x0c20f290,0x8a2de8:0x0c22053e,0x8a2df0:0x1440ffdb,
        0x8a2e84:0x0c20f3a2,0x8a2e94:0x0c22053e,0x8a2ea0:0x0c20f26c,
        0x8a2f04:0x0c228dce,0x8a2f0c:0x04410003,0x8a2f28:0x46010034,
        0x8a37e8:0xc64c003c,0x8a3800:0x1040001a,0x8a3850:0x8fa20064,
        0x881584:0x0c22af72,0x88158c:0x8e030544,0x88172c:0x0c22b55e,
        0x885aec:0x0040f809,0x885b3c:0x0040f809,0x885bd0:0x0040f809,
    }
    for pc,w in key_words.items(): assert checked[pc]==w,hx(pc)
    # Names are recovered original SNR export records; slot words are checked
    # against original REL plus the explicit static relocation manifest.
    symbols = {s['name']:s for s in json.loads((HERE/'SUPPORT.REL.symbols.json').read_text())}
    vtables = []
    for name,offset,target in [('_vt$9VICSprite',0x20,0x8407e0),('_vt$9VIHSprite',0x20,0x863c70),
        ('_vt$14VISimpleSprite',0x20,0x88e150),('_vt$12VISkinSprite',0x20,0x88f048),
        ('_vt$13VISceneFilter',8,0x88cb98),('_vt$17VIWalkFloorFilter',8,0x8a3f00)]:
        table = 0x800000+symbols[name]['value']
        adj,ptr = word(table+offset),word(table+offset+4)
        assert adj==0 and ptr==target
        vtables.append({'symbol':name,'table':hx(table),'adjustment_slot':hx(table+offset),
            'this_adjustment':0,'function_slot':hx(table+offset+4),'target':hx(ptr),
            'body_in_selected_roots':target in ROOTS})
    gravity = {}
    for name,address in [('Gravity',0x8ff4f8),('WGravity',0x8ff508)]:
        bits = [word(address+i*4) for i in range(3)]
        gravity[name] = {'address':hx(address),'initial_bits':[hx(w) for w in bits],
            'initial_float32':[struct.unpack('<f',struct.pack('<I',w))[0] for w in bits],
            'constructor_target':'0x008a48f8 called by0x008a4ad8 with arguments1,65535',
            'constructor_value_bits':['0x00000000','0xc19ccccd' if name=='Gravity' else '0xbf800000','0x00000000'],
            'runtime_mutability':'Exported writable data; current runtime value is not established'}
    result = {
        'scope':'Immediate inherited walk-control and actor collision boundary; static source proof only',
        'script_sha256':sha(Path(__file__).read_bytes()),'source_elf_sha256':sha(elf.data),
        'original_support_sha256':sha(original),'address_model':'SUPPORT synthetic0x800000 + recovered REL file offset',
        'functions':records,'instruction_words':sum(r['bytes']//4 for r in records),
        'checked_words':len(checked),'checked_relocations':len(used),'mismatches':0,
        'relocation_checks':list(used.values()),'key_asserted_words':{hx(k):hx(v) for k,v in key_words.items()},
        'vtables':vtables,'gravity_data':gravity,
        'process':{'entry':'0x008a10b8','normal_substep_order':['UpdatePhysics','AutoPitch','Move(int,scene)','UpdateDirections','UpdateLocomotion','commit112'],
            'returns':'All five work-call v0 results ignored by Process, including Move negative return; Process returns0',
            'current_block':'[0xA8,0x118)','committed_block':'[0x130,0x1A0)',
            'clear':'Current six forces E0..F4 cleared once after loop only when supplied integer is0; committed values are not cleared',
            'derived_outside_commit':'Directions74..A0, transition118 and gains11C..12C are outside both state blocks'},
        'state_fields':{'B0':'current anchor xyz','138':'committed anchor xyz','BC':'current heading/pitch/third angle',
            '144':'committed heading/pitch/third angle','C8':'linear velocity xyz','D4':'angular velocity xyz',
            'E0':'linear force xyz','EC':'angular force xyz','F8':'current flags','180':'committed flags',
            'FC':'current accepted floor height','184':'committed floor height','100':'numeric locomotion code',
            '188':'committed locomotion code','104':'current vertical smoothing offset','18C':'committed offset',
            '108':'target heading','10C':'last floor-query normal xyz','64':'base-filter excluded actor token'},
        'auto_pitch':{'entry':'0x008a3b20','target_order':['flagsF8&0x10A8: bits0xBDB2B8C2',
            'else flagsF8&0x854: current pitch','else clamp current pitch to fields68/6C for ordered limits'],
            'delta':'target-currentPitch','step':'field70*dt',
            'ascending':'if delta>=0: delta<=step snaps target, otherwise committedPitch148+step',
            'descending':'if delta<0: step<=delta snaps target, otherwise committedPitch148-step',
            'only_write':'C0','return':0,'domain':'Finite values and ordered min/max for stated clamp; no original execution'},
        'directions':{'entry':'0x008a3328','74':'HPR(headingBC,+0,thirdC4)',
            '8C':'HPR(headingBC,pitchC0,thirdC4)','80':'normalize(cross(vector74,worldY))',
            '98':'cross(vector8C,vector80); opposite cross order to view-camera second axis',
            'sign_fixture':'h=0,p=0 -> forward+Z,side-X,vector98=-Y in exact arithmetic'},
        'move':{'entry':'0x008a2a78','initial_sphere':'S=committedAnchor+(0,field38,0); E=currentAnchor+(0,field38,0); radius34',
            'query':'scene8814F8, initialized base filter excluded actor64; scene tests zero vs nonzero',
            'skitter':'up to2 calls when integer0, otherwise1; Skitter return ignored; scene query always follows',
            'fit':'CalcFit down sphere radius3C; up sphere only integer0; floor/ceiling hit points are sphere centers',
            'env':'optional VITransEnvRay environment ray and4 point-env queries; no environment data implementation',
            'failure':'negative initial sphere Init/CalcFit propagate -1; Process ignores Move result'},
        'actor_boundary':{'scene_path':['8814F8','8ABDC8','8ABE28','8B0390','8B0418','8B0768','8B0808'],
            'room_order':'room static sprite first, then actor linked list; traversal caches and shrinking endpoint retained by original',
            'actor_dispatch':'885A70 uses filter virtual slot+0C then sprite virtual slot+24 (signed16 this adjustment at respective slot-4)',
            'character_candidate':'VICSprite slot ->8407E0; if1168==0 uses capsule1148 ->8A5AA0 ->8A8408',
            'floor_filter':'8A3F00 returns GetActorSpriteType==5; nonzero skips actor; base exclusion not called by this override',
            'unresolved':'Actual scene sprite types, transforms, attachment runtime, full BSP/environment data, capsule contact numeric equivalence and actor response'},
        'next_kernel':'AutoPitch first (60 original words), then UpdateDirections (84 words) with checked finite HPR/Normalize seam; neither claims scene movement',
        'limits':['This is a boundary map, not a complete validated walking implementation.',
            'UpdateLocomotion numeric codes are preserved; full ordered classifier and downstream animation meanings not reconstructed here.',
            'Capsule leaves and coordinate transforms are identified as dependencies, not executed or numerically audited.',
            'Raw binary agreement validates provenance, not recovered C type inference or original runtime floating-point equivalence.',
            'No existing host, scene, renderer, firmware or source artifact was modified.'],
        'preserved_prior_artifacts_sha256':before}
    for p in preserved: assert sha(p.read_bytes())==before[str(p.relative_to(ROOT))]
    (HERE/'walk_next_boundary_focus.c').write_text('/* STATIC WALK BOUNDARY FOCUS; recovered pseudocode, not original source. */\n'+'\n'.join(blocks[a] for a in ROOTS),encoding='utf-8')
    (HERE/'WALK_NEXT_BOUNDARY.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('instruction_words','checked_words','checked_relocations','mismatches')}|{'functions':len(records)}))

if __name__=='__main__': main()
