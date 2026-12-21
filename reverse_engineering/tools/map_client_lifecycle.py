"""Reproduce the bounded static lifecycle map; never execute original game code.

Role labels are analyst hypotheses. Raw words, relocation records and strings are
checked independently of Ghidra's reconstructed C types. Run from any directory.
"""
from pathlib import Path
import csv
import hashlib
import json
import re
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'game_modules'
DECOMP = ROOT / 'decompiled/client_engine'

# address, proposed role, confidence in that role, concrete evidence / limitation
ROLES = [
    (0x512530, 'client entry and lifetime owner', 'high', 'Named client_main export; calls construct/init, predicate/frame loop, close/destruct. Return and local layout remain decompiler guesses.'),
    (0x40ad18, 'client object construction', 'high', 'Stores vtable and calls member constructors, initializes stop field +0x5c to zero. Does not establish original class size.'),
    (0x40b500, 'startup policy and journal staging', 'high', 'Disc identity check; journal open, timestamp/three strings/32-byte field/three flags written; calls 0x40b718.'),
    (0x40b718, 'service wiring and initialization', 'high', 'Reads startup journal; initializes console, raster, collision, audio, camera, dictionary, scene and UI; calls asset phase.'),
    (0x40bdb0, 'pregame asset and resource initialization', 'high', 'Repeated VICSFFile::Parse with named data2 packages, sky setup and load-time output.'),
    (0x40e398, 'continue predicate', 'high', 'Raw lw v0,0x5c(a0); jr ra; xori v0,v0,1. Observed stop states zero and one.'),
    (0x413270, 'frame orchestration', 'high', 'Console, journal dispatch, assembled messages, conditional renderer, sound, pacing, overlays and transport flush in one loop body.'),
    (0x41fcb0, 'journal record consumption and event dispatch', 'high', 'Reads record type and timestamp; dispatches types2-6 and end-frame FF; sets stop on type6.'),
    (0x413ce0, 'live event capture or end-frame journal marker', 'high', 'Mask bit2 polls console, bit1 polls datagrams; emits FF timestamp when neither yields an event.'),
    (0x413d80, 'console input to journal adapter', 'high', 'VIConsole::GetInput maps source event kinds1-4 into journal tags6,3,4,5.'),
    (0x414050, 'raw datagram to journal adapter', 'high', 'drdp_receive_packet result0 writes journal tag2, timer value, u16 length and bytes.'),
    (0x413c98, 'network service during loading', 'high', 'Calls journal pump with mask1, session-maintenance helper and drdp_flush.'),
    (0x420290, 'assembled DRDP message dispatch', 'high', 'drdp_receive, message metadata accessors, type dispatch, message_destroy; separate from raw packet journal.'),
    (0x40e5b0, 'periodic state serialization and publication', 'medium', 'Quantizes fields and calls connection_send(...,0x40); frame timer gates it. Exact actor fields and packet semantics remain unresolved.'),
    (0x4296d0, 'timeout-driven session maintenance candidate', 'medium', 'Caps connection timeout at1000, sends opcode0x992 plus fields and records time. Heartbeat-like purpose is inferred.'),
    (0x410c58, 'screen fade overlay', 'high', 'Uses particle delta time, solid-fill raster material and full-screen geometry.'),
    (0x40cda0, 'session disconnect and cleanup', 'high', 'Stops background sound, closes connection, flushes/destroys DRDP and clears session state. Does not itself set stop field +0x5c.'),
    (0x40cd50, 'client explicit close', 'high', 'Sets reason sentinel, invokes disconnect with0,1, clears a buffer and closes console.'),
    (0x40dcb8, 'client object destruction', 'high', 'Closes UI, clears loader/scene, closes audio/collision/raster, destroys members; flagbit1 controls optional deletion.'),
    (0x503368, 'journal object construction candidate', 'medium', 'Called for member +0x90; same object passed to reads/writes and Journal error assertions. Original class name not recovered.'),
    (0x5032b0, 'journal storage mode setup', 'medium', 'Switches memory/file recording/file reading behavior. Mode labels are inferred from IO branches.'),
    (0x804700, 'PS2 timer initialization', 'high', 'Configures RCNT0 registers and interrupt handler9.'),
    (0x8047c0, 'PS2 timer interrupt handler', 'high', 'Increments SystemTime by2, resets counter mode, executes SYNC/EI.'),
    (0x8047f8, 'timer read', 'high', 'Returns SystemTime; millisecond interpretation supported by callers, hardware rate not measured.'),
    (0x81c420, 'PS2 raster frame begin', 'high', 'Calls sceGsResetGraph, sceGsSyncV, sceGsSwapDBuffDc and writes GS mode.'),
    (0x81c4e8, 'PS2 raster frame end', 'high', 'Flushes, synchronizes EE DMA, flips and releases deferred work.'),
    (0x8bce28, 'console process wrapper', 'high', 'Directly calls VIPad::Process.'),
    (0x8be390, 'PS2 pad polling', 'high', 'Named VIPad::Process implementation behind console frame service.'),
    (0x8b6d48, 'audio frame service', 'high', 'Playback iteration, ADPCM/XM transfer initiation and StreamBgm calls.'),
    (0x801988, 'disc identity comparison', 'high', 'Compares stored ID against VIGetCurrentDiscId, returns negative on unavailable media.'),
]

STRINGS = [
    0x53fad0, 0x53faf8, 0x53fb28, 0x525bf8, 0x5259f0,
    0x525a08, 0x525a20, 0x525a30, 0x525a40, 0x525a50,
    0x525a68, 0x525a78, 0x525a88, 0x525aa0, 0x525ab8,
    0x525ad0, 0x525ae8, 0x525b00, 0x525b18, 0x525b28,
    0x525b38, 0x525b48, 0x5261c8, 0x5261e0,
]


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
        for start, end, off in self.segments:
            if start <= address and address+size <= end:
                return self.data[off+address-start:off+address-start+size]
        raise ValueError(f'Unmapped bytes {address:#x}+{size:#x}')


def hx(value):
    return f'0x{value:08x}'


def main():
    source = (DECOMP/'decompiled.c').read_text(encoding='utf-8')
    elf = Elf(OUT/'CLIENT.analysis.elf')
    metadata = json.loads((OUT/'CLIENT.analysis.json').read_text())
    assert hashlib.sha256(elf.data).hexdigest() == metadata['output_sha256']
    originals = {}
    for module in metadata['modules']:
        data = Path(module['input']).read_bytes()
        assert hashlib.sha256(data).hexdigest() == module['input_sha256']
        if module['name'] in ('CLIENT', 'SUPPORT'):
            originals[module['name']] = data
    with (DECOMP/'functions.tsv').open(encoding='utf-8') as f:
        functions = {int(row['address'], 16): row for row in csv.DictReader(f, delimiter='\t')}
    patches = json.loads((OUT/'CLIENT.analysis.patches.json').read_text())
    patch_by_address = {p['address']:p for p in patches}
    records = []
    checked_words = 0
    checked_relocations = 0
    for address, role, confidence, evidence in ROLES:
        row = functions[address]
        module = 'SUPPORT' if address >= 0x800000 else 'CLIENT'
        base = 0x800000 if module == 'SUPPORT' else 0x400000
        size = int(row['body_bytes'])
        marker = re.search(r'/\* ===== '+f'{address:08x}'+r' .*', source)
        assert marker and size % 4 == 0
        calls = []
        indirect = []
        for site in range(address, address+size, 4):
            word = struct.unpack('<I', elf.read(site,4))[0]
            original = struct.unpack_from('<I', originals[module], site-base)[0]
            patch = patch_by_address.get(site)
            expected = original
            if patch:
                assert patch['module'] == module and patch['old_word'] == original
                expected = patch['new_word']
                checked_relocations += 1
            assert word == expected, f'Word mismatch at{site:#x}'
            checked_words += 1
            if word >> 26 == 3:
                target = ((site+4)&0xf0000000) | ((word&0x3ffffff)<<2)
                calls.append({'site':hx(site), 'target':hx(target),
                    'target_name':functions.get(target,{}).get('name'),
                    'relocated_word':hx(word), 'original_word':hx(original),
                    'relocation_symbol':patch['symbol'] if patch else None,
                    'relocation_addend':hx(patch['addend']) if patch else None})
            elif word >> 26 == 0 and word & 63 == 9:
                indirect.append(hx(site))
        records.append({'address':hx(address), 'module':module,
            'source_offset':hx(address-base), 'exported_or_ghidra_name':row['name'],
            'proposed_role':role, 'confidence':confidence, 'evidence_and_limits':evidence,
            'decompiled_source_line':source.count('\n',0,marker.start())+1,
            'ghidra_body_bytes':size,
            'raw_direct_jal_sites_in_address_order':calls,
            'raw_indirect_jalr_sites':indirect})
    string_records = []
    for address in STRINGS:
        # All selected constants are CLIENT-local, null-terminated ASCII strings.
        offset = address-0x400000
        raw = originals['CLIENT']
        value = raw[offset:raw.index(b'\0',offset)].decode('ascii')
        assert elf.read(address,len(value)+1) == value.encode('ascii')+b'\0'
        refs = []
        for p in patches:
            if p['module']=='CLIENT' and p['symbol']=='' and p['addend']==offset and p['type'] in (5,6):
                owner = next((f for f in records if int(f['address'],16) <= p['address'] < int(f['address'],16)+f['ghidra_body_bytes']),None)
                if owner:
                    refs.append({'instruction':hx(p['address']), 'relocation_type':p['type'],
                        'function':owner['address'], 'relocated_word':hx(p['new_word'])})
        string_records.append({'address':hx(address),'source_offset':hx(offset),
            'value':value,'selected_function_relocation_xrefs':refs})
    main_calls = next(f for f in records if f['address']=='0x00512530')['raw_direct_jal_sites_in_address_order']
    wanted = {0x5125a0:0x40ad18,0x5125cc:0x40b500,0x512610:0x413270,
        0x512618:0x40e398,0x51262c:0x40cd50,0x512648:0x40dcb8}
    observed = {int(c['site'],16):int(c['target'],16) for c in main_calls}
    assert all(observed[s] == t for s,t in wanted.items())
    for site,target in ((0x512604,0x512618),(0x512624,0x512610)):
        word = struct.unpack('<I',elf.read(site,4))[0]
        signed = struct.unpack('<h',struct.pack('<H',word&0xffff))[0]
        assert site+4+(signed<<2) == target and word>>26 in (4,5)
    assert elf.read(0x40e398,12) == bytes.fromhex('5c00828c0800e00301004238')
    result = {'purpose':'Static analysis hypotheses and checked evidence; not original C++ types, ABI or runtime proof',
        'address_model':'CLIENT base0x00400000; SUPPORT base0x00800000; synthetic analysis addresses only',
        'input_elf_sha256':metadata['output_sha256'],
        'decompiled_c_sha256':hashlib.sha256((DECOMP/'decompiled.c').read_bytes()).hexdigest(),
        'original_modules':[{'name':m['name'],'sha256':m['input_sha256']} for m in metadata['modules']],
        'verification':{'checked_selected_contiguous_function_words':checked_words,
            'checked_relocated_words':checked_relocations,'mismatches':0,
            'main_six_calls_match':True,'main_pretest_and_back_edge_match':True,
            'continue_predicate_raw_words_match':True,
            'scope_limit':'Scans Ghidra body_bytes contiguously; no claim of complete indirect-call graph or original function boundaries'},
        'functions':records,'strings':string_records,
        'journal_record_layouts':[
            {'tag':'0x02','after_tag':'timestamp:u64; length:u16; datagram:length bytes','role':'raw network datagram'},
            {'tag':'0x03','after_tag':'timestamp:u64; field0:u8; field1:u8','role':'console kind2, exact event semantics unresolved'},
            {'tag':'0x04','after_tag':'timestamp:u64; field0:u32; field1:u32','role':'console kind3, exact event semantics unresolved'},
            {'tag':'0x05','after_tag':'timestamp:u64; field0:u8; field1:u8; words:20*u32','role':'console kind4, exact event semantics unresolved'},
            {'tag':'0x06','after_tag':'timestamp:u64','role':'request client loop stop'},
            {'tag':'0xff','after_tag':'timestamp:u64','role':'end current journal frame'}],
        'journal_limits':'Observed host little-endian raw scalar writes; not asserted to be a portable file schema. Journal tags differ from DRDP message types.',
        'unresolved':['Active-window virtual frame target and scene/collision simulation split',
            'Original client class layout and initialization argument ABI',
            'Exact network opcodes, session state enum, server compatibility',
            'Runtime timing, scene ordering under every state and constructor requirements']}
    (OUT/'CLIENT_LIFECYCLE.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/extract_focus.py'),str(DECOMP/'decompiled.c'),
        str(OUT/'client_lifecycle_focus.c'),'|'.join(f'{a:08x}' for a,*_ in ROLES)],check=True)
    print(json.dumps(result['verification'],indent=2))


if __name__ == '__main__':
    main()
