"""Reproduce selected original camera time/physics words and constant provenance.

Writes only CAMERA_TIMESTEP.json and camera_timestep_focus.c; no original execution.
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
from map_camera_collision_response import decode as previous_decode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ROOTS = [0x816e70, 0x83a0a8, 0x87e130, 0x87e140, 0x89e390, 0x89e4d8,
         0x89e6d0, 0x89ea58, 0x89f3b8, 0x89f6c0, 0x89f7d0, 0x89fa80,
         0x89faa0, 0x8a0d90, 0x8a0e00, 0x8a10b8, 0x8a1258, 0x8a3c10,
         0x8a49a0, 0x8de9c0]


def hx(n): return f'0x{n:08x}'
def sha(b): return hashlib.sha256(b).hexdigest()


def decode(pc, w):
    d = previous_decode(pc, w)
    if d: return d
    op, rs, rt, rd, shamt, fn = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31, w & 63
    imm = struct.unpack('<h', struct.pack('<H', w & 65535))[0]
    if w == 0: return {'op': 'nop'}
    if op == 0 and fn in (0x24, 0x2a, 0x2b, 0x2f, 0x0a, 0x0b):
        return {'op': {0x24:'and',0x2a:'slt',0x2b:'sltu',0x2f:'dsubu',0x0a:'movz',0x0b:'movn'}[fn], 'rs':rs,'rt':rt,'rd':rd}
    if op == 0 and fn in (0x00, 0x02, 0x03, 0x38, 0x3b, 0x3c, 0x3f):
        return {'op': {0:'sll',2:'srl',3:'sra',0x38:'dsll',0x3b:'dsra',0x3c:'dsll32',0x3f:'dsra32'}[fn], 'rt':rt,'rd':rd,'shift':shamt}
    if op in (6, 7, 20, 21, 22, 23):
        return {'op':{6:'blez',7:'bgtz',20:'beql',21:'bnel',22:'blezl',23:'bgtzl'}[op], 'rs':rs,'rt':rt,
                'likely':op>=20, 'target':hx(pc+4+imm*4)}
    if op in (0x1e, 0x1f): return {'op':'lq' if op == 0x1e else 'sq','base':rs,'register':rt,'offset':imm}
    if op == 17 and rs == 20 and fn == 32: return {'op':'cvt.s.w','fs':rd,'fd':shamt}
    return None


def constants(instructions, base, wanted):
    """Follow only immediate bit construction in a specified straight-line initializer.

    This is not a CPU interpreter: no control transfers, memory loads or calls run.
    """
    gpr = {0:0}; fpr = {}; result = {}
    for ins in instructions:
        op = ins.get('op')
        if op == 'lui': gpr[ins['rt']] = (ins['immediate'] & 65535) << 16
        elif op == 'ori' and ins['rs'] in gpr: gpr[ins['rt']] = gpr[ins['rs']] | ins['immediate']
        elif op == 'addiu' and ins['rs'] in gpr: gpr[ins['rt']] = (gpr[ins['rs']] + ins['immediate']) & 0xffffffff
        elif op == 'mtc1' and ins['rt'] in gpr: fpr[ins['fs']] = gpr[ins['rt']]
        elif op in ('sw','swc1') and ins['base'] == base and ins['offset'] in wanted:
            regs = fpr if op == 'swc1' else gpr
            assert ins['register'] in regs, ins
            bits = regs[ins['register']]; assert bits == wanted[ins['offset']], ins
            result[hx(ins['offset'])] = {'bits':hx(bits),'store_site':ins['pc'],
                                        'value':bits if ins['offset'] in (0,4) else struct.unpack('<f',struct.pack('<I',bits))[0]}
    assert len(result) == len(wanted), result
    return result


def camera_copy_proof(instructions, pointers, stack_pointers=None):
    """Annotate load/store origins in one straight-line copy span, no code execution."""
    pointers = dict(pointers); stack_pointers = stack_pointers or {}; values = {}; floats = {}; stores = []
    for ins in instructions:
        op = ins.get('op')
        if op == 'addiu' and ins['rs'] in pointers:
            pointers[ins['rt']] = pointers[ins['rs']] + ins['immediate']
        elif op in ('ld','lw','lwc1'):
            base, register, offset = ins['base'],ins['register'],ins['offset']
            if op == 'lw' and base == 29 and offset in stack_pointers:
                pointers[register] = stack_pointers[offset]; values.pop(register,None)
            elif base in pointers:
                origin = pointers[base] + offset
                if op == 'lwc1': floats[register] = (origin,4)
                else:
                    values[register] = (origin,8 if op == 'ld' else 4)
                    pointers.pop(register,None)
        elif op in ('sd','sw','swc1') and ins['base'] in pointers:
            source = floats if op == 'swc1' else values
            if ins['register'] in source:
                origin,width = source[ins['register']]; dest = pointers[ins['base']] + ins['offset']
                if 0x1a0 <= origin < 0x1f0:
                    assert dest == origin + 0x58, ins
                    stores.append({'site':ins['pc'],'source_offset':hx(origin),'destination_offset':hx(dest),'bytes':width})
    expected = {(0x1a0,8)} | {(i,4) for i in range(0x1a8,0x1f0,4)}
    assert {(int(item['source_offset'],16),item['bytes']) for item in stores} == expected
    assert sum(item['bytes'] for item in stores) == 80
    return stores


def main():
    preserve = [HERE/'CAMERA_COLLISION_RESPONSE.md', HERE/'CAMERA_COLLISION_RESPONSE.json',
                ROOT/'native_prototype/camera_state/checkpoint.json', ROOT/'native_prototype/sphere_query/checkpoint.json']
    before = {str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in preserve}
    meta = json.loads((HERE/'CLIENT.analysis.json').read_text()); elf = Elf(HERE/'CLIENT.analysis.elf')
    assert sha(elf.data) == meta['output_sha256']
    modules = {}
    for m in meta['modules']:
        if m['name'] in ('CLIENT','SUPPORT'):
            data = Path(m['input']).read_bytes(); assert sha(data) == m['input_sha256']; modules[m['name']] = data
    patches = {p['address']:p for p in json.loads((HERE/'CLIENT.analysis.patches.json').read_text())}
    checked, used = {}, {}
    def word(pc):
        module, base = ('SUPPORT',0x800000) if pc >= 0x800000 else ('CLIENT',0x400000)
        original = struct.unpack_from('<I', modules[module], pc-base)[0]; expected = original
        if pc in patches:
            patch = patches[pc]; assert patch['module'] == module and patch['old_word'] == original
            expected = patch['new_word']; used[pc] = patch
        got = elf.word(pc); assert got == expected, hx(pc); checked[pc] = got; return got
    text = (ROOT/'decompiled/client_engine/decompiled.c').read_text()
    blocks = {int(m[1],16):m[0] for m in re.finditer(r'/\* ===== ([0-9a-f]+) .*? ===== \*/.*?(?=/\* ===== |\Z)',text,re.S)}
    with (ROOT/'decompiled/client_engine/functions.tsv').open() as f:
        funcs = {int(r['address'],16):r for r in csv.DictReader(f,delimiter='\t')}
    records = []
    for address in ROOTS:
        count = int(funcs[address]['body_bytes']); assert count % 4 == 0
        instructions, calls = [], []
        for pc in range(address,address+count,4):
            w = word(pc); d = decode(pc,w); ins = {'pc':hx(pc),'word':hx(w)}
            if d: ins.update(d)
            instructions.append(ins)
            if d and d['op'] == 'jal':
                target = int(d['target'],16)
                calls.append({'site':hx(pc),'target':hx(target),'name':funcs.get(target,{}).get('name'),'word':hx(w)})
        records.append({'address':hx(address),'name':funcs[address]['name'],'bytes':count,'calls':calls,
                        'instructions':instructions,'warnings':[l for l in blocks[address].splitlines() if 'WARNING:' in l],
                        'relocated_bytes_sha256':sha(b''.join(struct.pack('<I',checked[pc]) for pc in range(address,address+count,4)))})
    by_address = {int(r['address'],16):r for r in records}
    expected = {
        0x89e798:0x0043902f, 0x89e7b8:0x460c0302, 0x89e890:0x1a40005c,
        0x89e8d4:0x00b2102a, 0x89e8dc:0x0245802f, 0x89e8e8:0x10000016,
        0x89e904:0x00d2182a, 0x89e90c:0x0243800a, 0x89e924:0x46806320,
        0x89e930:0x0c227a96, 0x89e93c:0x0c227b7c, 0x89e948:0x0250902f,
        0x89e9fc:0x1e40ffb4, 0x89ea04:0x0c227ea0, 0x89ea18:0x0c227e1e,
        0x89ea7c:0xafa00004, 0x89ea84:0xafa00008, 0x89eb0c:0x46030002,
        0x89eb18:0x46011082, 0x89eb4c:0x46010034, 0x89eb80:0x46000834,
        0x89ebc0:0x46001034, 0x89ebe8:0x46020036, 0x89ec6c:0x46001034,
        0x89ec94:0x46020036, 0x89ed1c:0x46010036, 0x89ed54:0x46010036,
        0x89ed68:0xe60101d0, 0x89ed04:0x1040000c,
    }
    for pc,w in expected.items(): assert checked[pc] == w, hx(pc)
    camera_defaults = constants([i for i in by_address[0x89e390]['instructions'] if 0x89e3c4 <= int(i['pc'],16) <= 0x89e4a8],16,
        {0x250:0x3fc90fdb,0x254:0x413c0000,0x258:0x3c23d70a,0x25c:0x3c23d70a,
         0x260:0x3fc00000,0x264:0x41c80000,0x280:0x40490fdb,0x284:0x41bc0000,0x288:0x40400000})
    step_defaults = constants(by_address[0x8a3c10]['instructions'],4,{0:32,4:200})
    # One source register is initialized to zero at each clear store; no memory interpreted.
    clear = by_address[0x89fa80]['instructions']
    assert checked[0x89fa80] == 0x248301c4  # v1 = this+0x1c4
    assert {(0 if i['base']==4 else 0x1c4)+i['offset'] for i in clear
            if i.get('op') == 'sw' and i['base'] in (3,4) and i['register'] == 0} == {0x1c4,0x1c8,0x1cc,0x1d8}
    process = by_address[0x89e6d0]['instructions']
    zero_copy = camera_copy_proof([i for i in process if 0x89e7cc<=int(i['pc'],16)<=0x89e88c],{17:0})
    loop_copy = camera_copy_proof([i for i in process if 0x89e944<=int(i['pc'],16)<=0x89ea00],
        {17:0,19:0x1a0,20:0x1f8,23:0x1c4,30:0x21c,21:0x1dc,22:0x234},
        {0x24:0x204,0x28:0x1ac,0x2c:0x210,0x30:0x1b8})
    result = {
        'scope':'Original Process time policy and UpdateCameraPhysics arithmetic; static evidence, no dynamic loop implementation',
        'script_sha256':sha(Path(__file__).read_bytes()),'source_elf_sha256':sha(elf.data),
        'original_modules_sha256':{name:sha(data) for name,data in modules.items()},
        'address_model':'Synthetic CLIENT0x400000 / SUPPORT0x800000; subtract module base for recovered REL offset',
        'functions':records,'checked_words':len(checked),'checked_relocations':len(used),'mismatches':0,
        'relocation_checks':list(used.values()),'key_asserted_words':{hx(pc):hx(w) for pc,w in expected.items()},
        'step_defaults':step_defaults,'camera_defaults':camera_defaults,
        'camera_copy_proof':{'zero_elapsed':zero_copy,'loop_commit':loop_copy,
                            'method':'Static load/store origin annotation; loop pointer seeds from checked prelude0x89e898..e8c8'},
        'time_conversion':{'bits':'0x3a83126f','value':struct.unpack('<f',struct.pack('<I',0x3a83126f))[0],
                           'full_delta':'signed64 via __floatdisf; then multiply conversion',
                           'physics_step':'signed low32 via cvt.s.w; then multiply conversion',
                           'units':'scene ticks treated as milliseconds, dt seconds; no clock-source execution'},
        'schedule_contract':{'elapsed':'scene.time[0x480] - committedCamera.time[0x1f8], signed64',
            'before':'WalkControl::Process(this,0,scene); mode3 heading from prior camera position minus updated anchor; effects once with full elapsed',
            'negative':'no camera physics/MoveCamera/commit; still clear current camera forces and SetCamera',
            'zero':'MoveCamera then copy current camera state to committed',
            'positive':'if remaining>max_gap: consume=remaining-max_gap; advance clock only. Otherwise consume=min(remaining,step); set current clock; UpdateCameraPhysics; MoveCamera. Subtract consume and commit on both branches; loop while remaining>0',
            'after':'clear current camera forces, then SetCamera; committed forces are not cleared here',
            'commit':'current[0x1a0:0x1f0] -> committed[0x1f8:0x248],80bytes, excluding force gains0x1f0/0x1f4',
            'scene':'scene object/time passed unchanged to each camera substep; no SetTime call in Process'},
        'physics_contract':{
            'angular_damping':'ka=powf(field258,dt); q=forceH*dt; h=(h+(q*dt)*ka)+(oldVH*dt)*ka; vH=(oldVH+q)*ka',
            'unused_angular_lanes':'vP=(oldVP+forceP*dt)*0; vR=(oldVR+forceR*dt)*0; free integration does not update pitch/roll',
            'heading':'flag1: local target adjusts once by +/-2pi only for delta outside strict +/-pi; ascending snaps/clears on newH>target; descending on newH<=target; completion clears camera1 and walk0x200. Always fmodf(h,2pi)',
            'pitch':'flag8: same ascending strict / descending inclusive crossing; clears camera8; no wrap or generic pitch clamp',
            'radial':'kr=powf(field25c,dt); q=forceD*dt; d=(d+(q*dt)*kr)+(oldVD*dt)*kr; vD=(oldVD+q)*kr',
            'distance_requests':'flag2 takes priority over4; d-=field284*dt. flag2 clears at d<=min then overall clamp; flag4 snaps to field288 and clears at d<=field288; other bit retained',
            'range':'for finite ordered min<=max, d=min(max(d,min),max); velocity is not zeroed by range or transition clamp',
            'force_gain':'at initialization t0=float(step_ms)*0.001f; k=powf(damping,t0); gain=(speed-speed*k)/(k*t0); speeds field250/angular and254/radial; gains field1f0/1f4',
            'inputs':'OrbitRight and OrbitIn act only modes1/3; finite input clamp[-1,1]; add gainH*u to heading force; add -gainD*u to radial force'},
        'boundary_expectations':[
            {'elapsed_ms':-1,'physics_steps_ms':[],'move_calls':0,'commits':0,'effect_delta_ms':-1},
            {'elapsed_ms':0,'physics_steps_ms':[],'move_calls':1,'commits':1,'effect_delta_ms':0},
            {'elapsed_ms':32,'physics_steps_ms':[32],'move_calls':1,'commits':1,'effect_delta_ms':32},
            {'elapsed_ms':33,'physics_steps_ms':[32,1],'move_calls':2,'commits':2,'effect_delta_ms':33},
            {'elapsed_ms':200,'physics_steps_ms':[32,32,32,32,32,32,8],'move_calls':7,'commits':7,'effect_delta_ms':200},
            {'elapsed_ms':201,'skipped_ms':1,'physics_steps_ms':[32,32,32,32,32,32,8],'move_calls':7,'commits':8,'effect_delta_ms':201},
            {'elapsed_ms':1000,'skipped_ms':800,'physics_steps_ms':[32,32,32,32,32,32,8],'move_calls':7,'commits':8,'effect_delta_ms':1000}],
        'preserved_prior_artifacts_sha256':before,
        'limits':['No authored dynamic loop or original CPU/PS2 execution; boundary tables derive from selected branches.',
                  'powf/fmodf and float conversion implementation are linked and identified, not proven host-bitwise equivalent.',
                  'Finite ordered range/positive step and gap are the useful domain; original no guards for invalid timing parameters.',
                  'WalkControl deeper movement/physics, external clock source, camera effects rendering and mutable collision filters remain outside this implementation boundary.']}
    for p in preserve: assert sha(p.read_bytes()) == before[str(p.relative_to(ROOT))]
    (HERE/'camera_timestep_focus.c').write_text('/* STATIC CAMERA TIMESTEP FOCUS; recovered pseudocode, not original source or runtime. */\n'+ '\n'.join(blocks[a] for a in ROOTS),encoding='utf-8')
    (HERE/'CAMERA_TIMESTEP.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'functions':len(records),'words':len(checked),'relocations':len(used),'mismatches':0,'step_defaults':step_defaults}))


if __name__ == '__main__': main()
