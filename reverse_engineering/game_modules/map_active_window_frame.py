"""Reproduce one static virtual-dispatch seam; never execute original game code."""
from pathlib import Path
import csv
import hashlib
import json
import re
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DECOMP = ROOT / 'decompiled/client_engine'

# Client field, heap/embedded, constructor, vtable, inner callback, analyst role.
WINDOWS = [
    (0x2bb90, 'heap pointer', 0x4ae898, 0x535c78, 0x4ae970, 'successful-startup state machine'),
    (0x2bb78, 'heap pointer', 0x499cc0, 0x533f98, 0x49c1d8, 'world scene and HUD'),
    (0x2bb80, 'heap pointer', 0x4dc758, 0x53b2a0, 0x4dc8f8, 'shard/server selection candidate'),
    (0x2bb7c, 'heap pointer', 0x4b60b0, 0x536970, 0x4b6270, 'credential entry candidate'),
    (0x2bb84, 'heap pointer', 0x46b238, 0x52e490, 0x46b608, 'character selection and preview'),
    (0x2bb88, 'heap pointer', 0x46e298, 0x52e7b0, 0x46e6b8, 'character creation container candidate'),
    (0x2bb8c, 'heap pointer', 0x4ab080, 0x535290, 0x4ab0e0, 'loading/progress exclusion container'),
    (0x2bb98, 'embedded object', 0x48eb38, 0x5325b0, 0x48ebd0, 'error/message view'),
]
CORE = [0x40ad18, 0x40b718, 0x413270, 0x422c98, 0x8c7b18, 0x8c7cb0,
        0x8c7cb8, 0x8c7cc0, 0x8c7d68, 0x40d7a8, 0x40d800, 0x40d860, 0x41bcb0,
        0x41e500, 0x41e768, 0x423aa8, 0x423df0, 0x424010, 0x4ae950,
        0x411b80, 0x40f168, 0x411798]


def hx(n):
    return f'0x{n:08x}'


class Elf:
    def __init__(self, path):
        self.data = path.read_bytes()
        assert self.data[:6] == b'\x7fELF\x01\x01'
        off = struct.unpack_from('<I', self.data, 28)[0]
        size, count = struct.unpack_from('<HH', self.data, 42)
        self.segments = []
        for i in range(count):
            p = struct.unpack_from('<8I', self.data, off + size*i)
            if p[0] == 1:
                self.segments.append((p[2], p[2]+p[4], p[1]))

    def read(self, address, size):
        for start, end, offset in self.segments:
            if start <= address and address+size <= end:
                return self.data[offset+address-start:offset+address-start+size]
        raise ValueError(f'Unmapped read {address:#x}+{size:#x}')

    def word(self, address):
        return struct.unpack('<I', self.read(address, 4))[0]


def main():
    meta = json.loads((HERE/'CLIENT.analysis.json').read_text())
    elf = Elf(HERE/'CLIENT.analysis.elf')
    assert hashlib.sha256(elf.data).hexdigest() == meta['output_sha256']
    modules = {}
    for module in meta['modules']:
        if module['name'] in ('CLIENT', 'SUPPORT'):
            data = Path(module['input']).read_bytes()
            assert hashlib.sha256(data).hexdigest() == module['input_sha256']
            modules[module['name']] = data
    patches = json.loads((HERE/'CLIENT.analysis.patches.json').read_text())
    patch_by_addr = {p['address']: p for p in patches}
    source = (DECOMP/'decompiled.c').read_text(encoding='utf-8')
    blocks = {int(m[1],16): m[0] for m in re.finditer(
        r'/\* ===== ([0-9a-f]+) .*? ===== \*/.*?(?=/\* ===== |\Z)', source, re.S)}
    with (DECOMP/'functions.tsv').open(encoding='utf-8') as f:
        funcs = {int(r['address'],16): r for r in csv.DictReader(f, delimiter='\t')}
    words, relocs = set(), set()

    def checked_word(address):
        name, base = ('SUPPORT', 0x800000) if address >= 0x800000 else ('CLIENT', 0x400000)
        old = struct.unpack_from('<I', modules[name], address-base)[0]
        patch = patch_by_addr.get(address)
        expected = old
        if patch:
            assert patch['module'] == name and patch['old_word'] == old
            expected = patch['new_word']
            relocs.add(address)
        actual = elf.word(address)
        assert actual == expected, hx(address)
        words.add(address)
        return actual

    function_records = []
    selected = sorted(set(CORE + [w[2] for w in WINDOWS] + [w[4] for w in WINDOWS]))
    for address in selected:
        row = funcs.get(address)
        size = int(row['body_bytes']) if row else 8
        calls, indirect = [], []
        raw = []
        for pc in range(address, address+size, 4):
            word = checked_word(pc)
            raw.append(word)
            if word >> 26 == 3:
                target = ((pc+4)&0xf0000000) | ((word&0x3ffffff)<<2)
                calls.append({'site':hx(pc), 'target':hx(target),
                    'name':funcs.get(target,{}).get('name'), 'word':hx(word)})
            elif word >> 26 == 0 and word&63 == 9:
                indirect.append({'site':hx(pc), 'word':hx(word)})
        if row is None:
            assert raw == [0x03e00008, 0], 'Only proven jr-ra/nop stubs may lack a Ghidra function'
        function_records.append({'address':hx(address), 'name':row['name'] if row else None,
            'checked_contiguous_bytes':size, 'decompiled':address in blocks,
            'raw_return_stub':row is None, 'direct_jal_calls':calls, 'jalr_sites':indirect})
    windows = []
    for field, storage, constructor, table, callback, role in WINDOWS:
        assert f'DAT_{table:08x}' in blocks[constructor]
        constructor_refs = [p for p in patches if constructor <= p['address'] <
            constructor+int(funcs[constructor]['body_bytes']) and p['module']=='CLIENT'
            and p['symbol']=='' and p['addend']==table-0x400000]
        assert {p['type'] for p in constructor_refs} == {5, 6}
        constructor_stores = [pc for pc in range(constructor,
            constructor+int(funcs[constructor]['body_bytes']),4) if elf.word(pc)==0xae030020]
        assert len(constructor_stores)==1  # sw v1,0x20(s0), following the relocated table load
        assert max(p['address'] for p in constructor_refs) < constructor_stores[0]
        slots = []
        for adj_offset, pointer_offset, target in ((0x10,0x14,0x8c7cc0),(0x18,0x1c,callback)):
            adj_word = checked_word(table+adj_offset)
            ptr_word = checked_word(table+pointer_offset)
            adjustment = struct.unpack('<h',struct.pack('<H',adj_word&0xffff))[0]
            assert adjustment == 0 and ptr_word == target
            patch = patch_by_addr[table+pointer_offset]
            assert patch['type'] == 2
            if pointer_offset == 0x14:
                assert patch['symbol'] == 'OnDraw__5VIWnd' and patch['addend'] == 0
            else:
                assert patch['symbol'] == '' and patch['addend'] == target-0x400000
            slots.append({'this_adjustment_offset':hx(adj_offset),'this_adjustment':adjustment,
                'pointer_offset':hx(pointer_offset),'pointer_address':hx(table+pointer_offset),
                'target':hx(target),'relocation':patch})
        windows.append({'client_field_or_embedded_offset':hx(field), 'storage':storage,
            'constructor':hx(constructor),'vtable':hx(table),'analyst_role':role,
            'constructor_vtable_relocations':constructor_refs,
            'constructor_vtable_store':{'site':hx(constructor_stores[0]),'word':'0xae030020',
                'instruction':'sw v1,0x20(s0)'},'slots':slots,
            'inner_is_raw_return_stub':callback not in funcs})
    expected_dispatch = {
        0x413614:0x8ca20020, 0x413618:0x84440010, 0x41361c:0x8c430014,
        0x413620:0x0060f809, 0x413624:0x00a42021,
    }
    assert all(checked_word(a)==w for a,w in expected_dispatch.items())
    assert (elf.word(0x41360c)>>26)==4
    assert 0x413610+struct.unpack('<h',elf.read(0x41360c,2))[0]*4 == 0x413628
    inner_dispatch = {0x8c7cdc:0x8e220020,0x8c7ce0:0x84440018,
        0x8c7ce4:0x8c43001c,0x8c7ce8:0x0060f809,0x8c7cec:0x02242021}
    assert all(checked_word(a)==w for a,w in inner_dispatch.items())
    base_slots = {0x90c470:0,0x90c474:0x8c7cc0,0x90c478:0,0x90c47c:0x8c7d68}
    assert all(checked_word(a)==w for a,w in base_slots.items())
    support_symbols = {s['name']:s for s in json.loads((HERE/'SUPPORT.REL.symbols.json').read_text())}
    named_contract = {'_vt$5VIWnd':0x10c460,'OnDraw__5VIWnd':0xc7cc0,'OnDrawSelf__5VIWnd':0xc7d68}
    assert all(support_symbols[name]['value']==offset for name,offset in named_contract.items())
    direct_hops = {0x49c218:0x411b80,0x412314:0x87ea08,0x4aeb9c:0x40d800}
    assert all(checked_word(a)==0x0c000000|(target>>2) for a,target in direct_hops.items())
    state_xrefs = []
    for address, block in blocks.items():
        lines = [line.strip() for line in block.splitlines() if
            re.search(r'\b0xaf51\b|\b0x2bd44\b', line)]
        if lines:
            state_xrefs.append({'function':hx(address),'source_lines':lines})
    focus = '/* Selected Ghidra pseudocode, not original or buildable source. */\n\n'
    for address in selected:
        if address in blocks:
            focus += blocks[address]+'\n'
        else:
            focus += f'/* Raw {hx(address)}: 03E00008 jr ra; 00000000 nop. No Ghidra body exported. */\n\n'
    focus_path = HERE/'active_window_frame_focus.c'
    focus_path.write_text(focus,encoding='utf-8')
    result = {
        'scope':'Static active-window dispatch seam; original code was not executed.',
        'address_model':'CLIENT base0x400000; SUPPORT base0x800000; synthetic addresses.',
        'input_elf_sha256':meta['output_sha256'],
        'decompiled_c_sha256':hashlib.sha256((DECOMP/'decompiled.c').read_bytes()).hexdigest(),
        'original_modules':[{'name':m['name'],'sha256':m['input_sha256']} for m in meta['modules'] if m['name'] in modules],
        'receiver':{'active_window_field':'0x0002bd44','focus_window_field':'0x0002bd40',
            'vtable_in_window':'0x20','frame_jalr_site':'0x00413620',
            'dispatch_words':{hx(a):hx(w) for a,w in expected_dispatch.items()},
            'frame_exclusion_pointer_field':'0x0002bb8c','exclude_branch_target':'0x00413628'},
        'base_class_slot_contract':{'vtable':'0x0090c460','definitions':{
            name:hx(0x800000+offset) for name,offset in named_contract.items()},
            'OnDrawSelf_dispatch_words':{hx(a):hx(w) for a,w in inner_dispatch.items()},
            'base_slot_words':{hx(a):hx(w) for a,w in base_slots.items()}},
        'successful_startup_chain':['client+0x2BB90','vtable0x535C78','VIWnd::OnDraw0x8C7CC0','CLIENT0x4AE970'],
        'world_chain':['client+0x2BB78','vtable0x533F98','VIWnd::OnDraw0x8C7CC0','CLIENT0x49C1D8','CLIENT0x411B80'],
        'windows':windows,'functions':function_records,'textual_active_field_xrefs':state_xrefs,
        'verification':{'distinct_checked_words':len(words),'distinct_checked_relocations':len(relocs),
            'mismatches':0,'vtable_pairs_checked':len(windows)*2,'all_this_adjustments_zero':True,
            'raw_empty_callbacks':2,'frame_dispatch_instructions_match':True,
            'scope_limit':'Ghidra sizes checked as contiguous ranges; textual field xrefs are not exhaustive alias analysis.'},
        'focus_file':focus_path.name,'focus_sha256':hashlib.sha256(focus_path.read_bytes()).hexdigest(),
        'limits':['No game execution or original-runtime state capture.',
            'Nested child sets and visible flags remain dynamic; no claim of complete window tree.',
            'Role names for stripped CLIENT classes are analyst labels, not recovered class names.',
            'OnDraw includes state work through callbacks; not a pure render-only boundary.',
            'Null/constructing/destroying objects are not valid arbitrary dispatch states.']}
    (HERE/'ACTIVE_WINDOW_FRAME.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result['verification'],indent=2))


if __name__ == '__main__':
    main()
