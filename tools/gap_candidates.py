"""Propose bounded supplemental functions in gaps of the first Ghidra pass."""
import argparse
import json
import struct
from catalog import layout, read_tsv, ROOT, OUT, TARGETS


def candidates(target):
    known = {}
    if target=='Frontiers':
        report = json.loads((OUT/'systems.json').read_text('utf8'))
        for cl in report['class_tables']:
            for x in cl['slots']:
                known[int(x['target'],16)] = 'virtual table target'
        for key,info in report['character_stream']['key_groups_by_inferred_name'].items():
            known[int(info['accessor'],16)] = 'inferred key getter '+key
    rows = list(read_tsv(ROOT/'disassembly'/target/'gaps.tsv'))
    for _,_,mod,base,data in layout(target):
        if mod=='UTIL':
            continue  # embedded non-code and unresolved runtime transformations
        for r in rows:
            if mod!=r['module'] or r['any_nonzero']=='0':
                continue
            a,end = int(r['start'],16),int(r['end_exclusive'],16)
            while a+8 <= end:
                if a%8 or not any(data[a-base:a-base+4]):
                    a+=4
                    continue
                # A branch past the first return can reach a second return.
                # Exclude calls and jumps outside the span.
                upper = min(end,a+512)
                words = [v for v, in struct.iter_unpack('<I',data[a-base:upper-base])]
                if 0x03e00008 not in words[:-1]:
                    break
                n = words.index(0x03e00008)+2
                branches = []
                safe = True
                i = 0
                while i < n-2:
                    w = words[i]
                    op = w>>26
                    if op in (2,3) or (op==0 and w&63 in (8,9,12,13) and w!=0x03e00008):
                        safe = False
                    if op in (1,4,5,6,7,20,21,22,23) or w>>21 == 0x228:
                        dest = i+1+struct.unpack('<h',struct.pack('<H',w&65535))[0]
                        branches.append(dest)
                        if dest>=n and 0x03e00008 in words[dest:-1]:
                            n = words.index(0x03e00008,dest)+2
                        if not 0<=dest<n-1:
                            safe = False
                    i += 1
                if safe:
                    label = 'bounded branch candidate' if branches else 'straight-line leaf candidate'
                    yield (mod,f'{a:08x}',f'{a+4*n:08x}',known.get(a,label))
                a+=4*n


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('target',choices=TARGETS)
    args = cli.parse_args()
    entries = list(candidates(args.target))
    (OUT/(args.target+'_gaps.tsv')).write_text(''.join('\t'.join(r)+'\n' for r in entries),encoding='utf8')
    print(args.target,len(entries),'candidates')
