"""Review the 42 primary halts and four noncontiguous leaves, in isolation.

python -B tools/gap_review.py --ghidra   # fresh unsaved imports
python -B tools/gap_review.py            # verify the resulting files
"""
import argparse
from bisect import bisect_right
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from catalog import read_tsv, TARGETS
from audit_link import ROOT, OUT, check, segments

sys.path.insert(0, str(ROOT / 'reverse_engineering/module_research'))
from decode_dnas_spans import transform, inverse

SHA = {'Frontiers': '6a5f1ea44c6a9e2d319278fc536397b1e94ce8afea6c0d9f44c5d3a61c818b9b',
       'NTGUI2': 'c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'}
BASES = {'UTIL': 0x200000, 'SETUP': 0xb00000, 'STATION': 0xc00000, 'NTGUI2': 0x100000}
TABLES = {0x219020: (114,37), 0x262f20: (62017,30), 0x276f18: (11002,36),
          0x277cd4: (16002,13)}
PRIMARY = ROOT / 'decompiled/Frontiers'
REPORTS = OUT / 'gap_review'


def hx(value):
    return f'{value:08x}'


def read_image(target):
    raw = TARGETS[target].read_bytes()
    check(hashlib.sha256(raw).hexdigest() == SHA[target], 'unexpected ' + target + ' revision')
    return segments(raw)


def get_word(buf, base, pc):
    check(pc % 4 == 0 and base <= pc <= base + len(buf) - 4, 'bad address ' + hx(pc))
    return struct.unpack_from('<I', buf, pc-base)[0]


def reachable(words, start):
    """Both edges of BEQ/BNE and likely variants, with delay slots separate."""
    queue, flow, slots = [start], set(), set()
    while queue:
        pc = queue.pop()
        if pc in flow:
            continue
        check(pc in words, 'unbounded branch')
        flow.add(pc)
        word = words[pc]
        op = word >> 26
        if op in (4,5,20,21) or word == 0x03e00008:
            slots.add(pc + 4)
            if op:
                offset = ((word & 0xffff) ^ 0x8000) - 0x8000
                queue.extend([pc + 8, pc + 4 + 4 * offset])
        else:
            queue.append(pc + 4)
    check(slots <= words.keys() and not flow.intersection(slots), 'invalid delay slots')
    for pc in slots | flow:
        word = words[pc]
        if pc not in slots and (word >> 26 in (4,5,20,21) or word == 0x03e00008):
            continue
        check(word >> 26 in (9,10,15,35,43) or word == 0 or
              (word & 0xfc0007ff) == 0x2d, 'unsupported leaf word ' + hx(word))
    holes = words.keys() - flow - slots
    check(len(holes) == 1 and words[min(holes)] == 0 and start < min(holes) < max(words),
          'expected exactly one unreachable interior nop')
    return flow | slots, slots, min(holes)


def leaves(target, image):
    result = {}
    for row in read_tsv(ROOT / 'decompiled' / target / 'leaves.tsv'):
        if row['result'] in ('bounded','warning'):
            continue
        check(row['result'] == 'body differs from candidate', 'other unreviewed leaf failure')
        start, end = int(row['address'],16), int(row['end_exclusive'],16)
        base = BASES[row['module']]
        words = {a:get_word(image[base],base,a) for a in range(start,end,4)}
        covered, slots, hole = reachable(words,start)
        result[start] = dict(module=row['module'], end=end, hole=hole, covered=covered,
                             slots=slots, words=words)
    check(len(result) == 2, 'expected two rejected candidates per image')
    return result


def table_index(read, addr):
    family, count = TABLES[addr]
    check(read(addr) == count, f'bad table count {family}')
    meta = next_record = addr + 4 + count * 8
    entries = {}
    for i in range(count):
        tag = read(addr + 4 + 8*i)
        record = meta + read(addr + 8 + 8*i)
        check(tag and tag not in entries and record == next_record, 'unexpected record')
        entries[tag] = record
        next_record = record + 8 + 4*read(record + 4)
    return entries, next_record


def validate_helpers(read):
    """Require exact dispatch order and instruction matches including the two callees."""
    old = (0x277940,0x2779e0,0x277a80,0x277b40,0x277c00,0x277630,0x277708,0x277818)
    new = (0x218978,0x218a18,0x218ab8,0x218b78,0x218c38,0x218d10,0x218de8,0x218ef8)
    lengths = (0xa0,0xa0,0xc0,0xc0,0xd4,0xd8,0x110,0x128)
    for i, (a,b,size) in enumerate(zip(old,new,lengths)):
        check((read(0x2b5d88+4*i),read(0x2aeaf0+4*i)) == (a,b), 'dispatch table mismatch')
        diffs = [(read(a+n),read(b+n)) for n in range(0,size,4) if read(a+n)!=read(b+n)]
        check(diffs == [(0xc000000|0x262da0>>2, 0xc000000|0x242af0>>2)], 'handler mismatch')
    for i in range(0,0xa8,4):
        check(read(0x262da0+i) == read(0x242af0+i), 'predicate or normalizer differs')


def load_pair(reg, addr):
    """Expected LUI + ADDIU including signed low-half carry."""
    return [0x3c000000 | reg<<16 | (addr+0x8000)>>16, 0x24000000 | reg<<21 | reg<<16 | addr&0xffff]


def pair_bounds(read, forward, reverse):
    """Identify the complete call wrappers independently of Ghidra control flow."""
    start = forward + 0x38
    jal = 0x0c085ffc
    expect = (load_pair(3,start-16) + [0x8c620000,0x14400007,0] + load_pair(4,start) +
              [0x8c670008,0x8c65000c,jal,0x8c660004,0x08000000 | start>>2,0])
    check([read(a) for a in range(forward-36,forward+16,4)] == expect, 'forward wrapper')
    key, tag = read(start-12), read(start-8)
    end = start + (key ^ read(start-4))
    check(read(start-16)==0 and start < end < 0x28cf00 and not end%4 and
          reverse-end in (0x44,0x48,0x4c), 'unpaired descriptors')
    check(read(end)==0x1000000a and read(end+4)==0 and read(end+36)==tag+1 and
          read(end+32)^read(end+40)==end-start, 'reverse descriptor mismatch')
    check([read(a) for a in range(end+44,end+60,4)] == load_pair(2,end+32)+load_pair(4,end),
          'reverse pointers')
    setup = [read(a) for a in range(end+60,reverse+8,4)]
    check(read(reverse)==jal and all(w in setup for w in (0x8c450008,0x8c460000,0x8c470004)),
          'reverse arguments')
    return start,end,key,tag


def review_util(buf):
    def read(pc):
        return get_word(buf,BASES['UTIL'],pc)
    validate_helpers(read)
    records = {a:table_index(read,a) for a in TABLES}
    refs = defaultdict(list)
    for row in read_tsv(ROOT / 'disassembly/Frontiers/references.tsv'):
        if row['to'] in ('00219020','00262f20','00276f18','00277cd4'):
            check(row['kind']=='READ','non-read xref to table')
            refs[int(row['to'],16)].append(row['from'])
    check(all(len(refs[a])==2 for a in TABLES), 'unexpected table xrefs')
    halts = {int(row['address'],16):row for row in read_tsv(PRIMARY/'quality_audit.tsv')
             if int(row['bad_instruction_halts']) or int(row['unimplemented_halts'])}
    callers = {int(row['caller_address'],16):row['caller_name'] for row in read_tsv(PRIMARY/'calls.tsv')
               if row['callee_address']=='00217ff0'}
    check(len(halts)==42 and len(callers)==48 and halts.keys()-callers.keys()==TABLES.keys(),
          'unexpected halt/caller coverage')
    functions = sorted(int(r['address'],16) for r in read_tsv(PRIMARY/'functions.tsv'))
    prior = json.loads((OUT/'Frontiers.json').read_text(encoding='utf8'))['spans']
    for addr,(family,count) in TABLES.items():
        if family!=114:
            subset = {int(r['tag'],16):int(r['metadata'],16) for r in prior
                      if int(r['family'])==family and r['metadata']}
            check(subset==records[addr][0], 'prior family table mismatch')
    occupied = {a for r in prior for a in range(int(r['start'],16),int(r['end_exclusive'],16),4)}
    rel = {read(read(0x200004)+i*12) for i in range(read(0x200008))}
    calls = [a for a in range(0x200100,0x28cf00,4) if read(a)==0x0c085ffc]
    check(len(calls)==102, 'unexpected helper call count')
    tags = records[0x219020][0].copy()
    overlay, spans = {}, []
    for a,b in zip(calls[::2],calls[1::2]):
        start,end,key,tag = pair_bounds(read,a,b)
        caller = functions[bisect_right(functions,a)-1]
        check(caller in callers, 'callsite attribution')
        record = tags.pop(tag) if tag else None
        skipped = set()
        if record:
            offsets = [read(record+8+4*i) for i in range(read(record+4))]
            skipped = {start-read(record)+offset for offset in offsets}
            check(len(skipped)==len(offsets), 'duplicate exclusion')
        region = range(start,end,4)
        check(set(region).isdisjoint(occupied) and set(region)&rel==skipped, 'overlap or exclusions')
        occupied.update(region)
        steps = [key>>(i*4)&7 for i in range(key>>28&7 or 5)]
        for pc in region:
            if pc in skipped:
                continue
            original = value = read(pc)
            for s in steps:
                value = transform(value,s)
            back = value
            for s in reversed(steps):
                back = inverse(back,s)
            check(back==original, 'word transform round trip')
            overlay[pc] = (original,value)
        spans.append(dict(entry=caller,forward=a,reverse=b,start=start,end=end,tag=tag,
                          record=record,skipped=skipped))
    check(not tags and {r['entry'] for r in spans}==callers.keys(), 'incomplete table or callers')
    return dict(records=records,refs=refs,halts=halts,callers=callers,spans=spans,overlay=overlay)


def ghidra(target, data, leaves_by_entry, java_home):
    """Only manipulate newly imported unsaved memory using a private cache."""
    tool = ROOT/'reverse_engineering/vendor/ghidra_12.1.3_PUBLIC/support/analyzeHeadless.bat'
    check(tool.is_file() and (java_home/'bin/javac.exe').is_file(), 'Ghidra or JDK missing')
    home = OUT / 'gap_review_cache' / target
    home.mkdir(parents=True,exist_ok=True)
    env = dict(os.environ, JAVA_HOME=str(java_home), PATH=str(java_home/'bin')+';'+os.environ['PATH'],
               APPDATA=str(home), LOCALAPPDATA=str(home), USERPROFILE=str(home),
               JAVA_TOOL_OPTIONS='-Duser.home="'+str(home)+'"')
    with TemporaryDirectory(dir=home) as tmp:
        run = Path(tmp)
        overlay = data['overlay'] if target=='Frontiers' else {}
        entries = [hx(e) for e in sorted(data['callers'])] if target=='Frontiers' else []
        entries += [f"{pc:08x}\t{r['end']:08x}\t{r['hole']:08x}" for pc,r in leaves_by_entry.items()]
        (run/'entries.tsv').write_text('\n'.join(entries)+'\n',encoding='ascii')
        (run/'words.tsv').write_text(''.join(f'{a:08x}\t{x:08x}\t{y:08x}\n'
                                              for a,(x,y) in overlay.items()),encoding='ascii')
        cmd = [str(tool),str(run),'Gaps','-import',str(TARGETS[target]),'-readOnly','-noanalysis',
               '-processor','r5900:LE:32:default','-cspec','default','-scriptPath',
               str(OUT/'gap_review_scripts'),'-postScript','ReviewDiscGaps.java',str(run),
               '-max-cpu','3','-log',str(home/'headless.log'),'-scriptlog',str(home/'scripts.log')]
        proc = subprocess.run(cmd,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (home/'console.log').write_bytes(proc.stdout)
        if proc.returncode or b'Disc gap review complete' not in proc.stdout:
            raise RuntimeError('Ghidra failed. See '+str(home/'console.log'))
        dest = REPORTS/target
        dest.mkdir(parents=True,exist_ok=True)
        for file in ('pseudo.c','functions.tsv','instructions.tsv'):
            (dest/file).write_bytes((run/file).read_bytes())


def verify_reports(target, image, data, by_entry):
    """Check all body addresses, words and delay slots against independent sources."""
    folder = REPORTS/target
    rows = {int(r['entry'],16):r for r in read_tsv(folder/'functions.tsv')}
    text = (folder/'pseudo.c').read_text(encoding='utf8')
    callers = data['callers'] if target=='Frontiers' else {}
    check(rows.keys()==by_entry.keys() | callers.keys(), 'missing supplemental function')
    check('halt_baddata(' not in text and 'halt_unimplemented(' not in text, 'remaining halt')
    instr, slots = defaultdict(set), defaultdict(set)
    for row in read_tsv(folder/'instructions.tsv'):
        entry,pc = int(row['entry'],16), int(row['address'],16)
        check(entry in rows and pc not in instr[entry], 'instruction index')
        module = by_entry[entry]['module'] if entry in by_entry else 'UTIL'
        base = BASES[module]
        original = get_word(image[base],base,pc)
        expected = data['overlay'].get(pc,(original,original))[1] if module=='UTIL' else original
        check(expected==int(row['word'],16), 'unexpected word at '+hx(pc))
        instr[entry].add(pc)
        if row['delay_slot']=='1':
            slots[entry].add(pc)
    for entry,row in rows.items():
        check(len(instr[entry])*4==int(row['bytes'])>=8 and int(row['halt_count'])==0,
              'incomplete body '+hx(entry))
        check(text.count(f"/* ===== {entry:08x} {row['name']} ===== */")==1, 'pseudocode entry')
    for pc,leaf in by_entry.items():
        check(instr[pc]==leaf['covered'] and slots[pc]==leaf['slots'], 'leaf CFG disagreement')
    if callers:
        for span in data['spans']:
            pcs = instr[span['entry']]
            check({span[k] for k in ('forward','start','end','reverse')}<=pcs, 'missing call or edge')
            region = set(range(span['start'],span['end'],4))
            other = region-pcs
            check(other.isdisjoint(span['skipped']), 'unlisted relocation')
            span['listed'] = len(region)-len(other)
            span['zeros'] = 0
            for pc in other:
                word = data['overlay'][pc][1]
                check(all(32<=b<=126 or b in (0,9,10,13) for b in word.to_bytes(4,'little')),
                      'unclassified word '+hx(pc))
                span['zeros'] += word==0
    return len(rows), sum(map(len,instr.values()))


def report_tables(data, all_leaves):
    tables = {}
    tables['tables.tsv'] = ['address\tend_exclusive\tname\tfamily\trecords\tread_xrefs']
    for pc,(family,count) in TABLES.items():
        name, end = data['halts'][pc]['name'], data['records'][pc][1]
        refs = ','.join(data['refs'][pc])
        tables['tables.tsv'].append(f'{pc:08x}\t{end:08x}\t{name}\t{family}\t{count}\t{refs}')
    tables['spans.tsv'] = ['entry\tname\tprimary_halt\tfirst_call\tstart\tend_exclusive\tsecond_call'
                           '\ttag\tmetadata\twords\trelocations\tlisted\tnonzero_text_like\tother_zero']
    for r in data['spans']:
        pc = r['entry']
        prior = data['halts'].get(pc)
        kind = ('bad' if int(prior['bad_instruction_halts']) else 'unimplemented') if prior else 'none'
        n = (r['end']-r['start'])//4
        fields = [hx(pc),data['callers'][pc],kind,*(hx(r[k]) for k in
                  ('forward','start','end','reverse','tag')),hx(r['record']) if r['record'] else '',
                  n,len(r['skipped']),r['listed'],n-r['listed']-r['zeros'],r['zeros']]
        tables['spans.tsv'].append('\t'.join(map(str,fields)))
    tables['leaves.tsv'] = ['target\tmodule\taddress\tend_exclusive\tunreachable_nop\twords\tdelay_slots']
    for target,items in all_leaves.items():
        for pc,r in items.items():
            fields = [target,r['module'],hx(pc),hx(r['end']),hx(r['hole']),len(r['covered']),len(r['slots'])]
            tables['leaves.tsv'].append('\t'.join(map(str,fields)))
    return {name:'\n'.join(lines)+'\n' for name,lines in tables.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ghidra',action='store_true',help='regenerate supplemental exports')
    parser.add_argument('--java-home',type=Path,default=Path(r'C:\Program Files\Zulu\zulu-25'))
    args = parser.parse_args()
    images = {t:read_image(t) for t in SHA}
    data = review_util(images['Frontiers'][BASES['UTIL']])
    all_leaves = {t:leaves(t,image) for t,image in images.items()}
    for target,image in images.items():
        if args.ghidra:
            ghidra(target,data,all_leaves[target],args.java_home)
            check(image==read_image(target),'input changed')
        n,words = verify_reports(target,image,data,all_leaves[target])
        print(f'{target} {n} supplemental bodies, {words} words')
    for name,body in report_tables(data,all_leaves).items():
        output = REPORTS/name
        if args.ghidra:
            output.write_text(body,encoding='utf8')
        check(output.read_text(encoding='utf8')==body,'stale report '+name)
    print('42 primary halts reviewed, 4 supplemental leaves recovered, 51 UTIL spans checked')


if __name__=='__main__':
    main()
