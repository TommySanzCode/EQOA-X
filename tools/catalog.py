"""Index both EE address spaces and check every listed instruction against its ELF.

python -B tools/catalog.py build
python -B tools/catalog.py enrich
python -B tools/catalog.py find client_main
python -B tools/catalog.py show 00512530
python -B tools/catalog.py refs 00512530
python -B tools/catalog.py strings "session.id"
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import struct
from tempfile import TemporaryDirectory

from audit_link import check, segments, BASES, ROOT, OUT

DB = OUT/'code.sqlite'
TARGETS = {'Frontiers':OUT/'Frontiers.elf','NTGUI2':ROOT/'extracted/NTGUI2.ELF'}
FOCUS = {0x100008,0x100200,0x100e40,0x101628,0x101648,0x1016b8,0x101b30,0x101ed8,
         0x512530,0x40ad18,0x40b500,0x40b718,0x40bdb0,0x40e398,0x413270,0x40d8c8,
         0x40cd50,0x40dcb8,0xb00100,0xc00100,0xc010c0,0xc015b8,0xa03020,0xa03380}
ISO_C = set(('abort abs acos asin atan atan2 atof atoi atol bsearch calloc ceil clearerr clock close '
             'cos cosh div exit exp fabs fclose feof ferror fflush fgetc fgets floor fmod fopen fprintf '
             'fputc fputs fread free freopen frexp fscanf fseek ftell fwrite getchar getenv isalnum '
             'isalpha isdigit isspace isupper labs ldexp ldiv localeconv log log10 longjmp malloc '
             'memchr memcmp memcpy memmove memset modf open perror pow printf putchar puts qsort '
             'rand read realloc remove rename rewind scanf setjmp setlocale setvbuf sin sinh sprintf '
             'snprintf sqrt srand sscanf strcat strchr strcmp strcoll strcpy strcspn strdup strerror '
             'strlen strncasecmp strncat strncmp strncpy strpbrk strrchr strspn strstr strtod strtok '
             'strtol strtoul tan tanh time tolower toupper ungetc vfprintf vprintf vsnprintf vsprintf '
             'write').split())


def classify(module, symbol):
    """Conservative name hints, never a substitute for function identification."""
    if not symbol:
        return 'unnamed'
    if symbol.startswith(('sce','_sce','__sce','ezNet','lgKb','snDll','snInitDll')) or symbol in {
        'FlushCache','LoadExecPS2','CreateThread','StartThread','ExitThread','VSync','GetThreadId',
        'AddDmacHandler','AddIntcHandler','RemoveDmacHandler','RemoveIntcHandler','SetAlarm','Exit'}:
        return 'platform/SDK'
    if symbol.startswith(('inflate','deflate','zlib','adler32','crc32','compress2','uncompress')):
        return 'compression'
    if symbol in ISO_C or symbol in {k+'f' for k in ('sin','cos','acos','asin','atan','atan2',
            'sqrt','pow','fabs','exp','tan','log','fmod','ceil','floor')}:
        return 'C/math'
    if re.search('type_info|bad_alloc|bad_cast|bad_exception|exception|^__do_global|^__tf|^__rtti|'
                 '^__dynamic_cast|^__.*di3$|^__throw|^__.*register_frame|^sn_.*frame',symbol):
        return 'compiler/runtime'
    if 'VI' in symbol or symbol in ('main','client_main__FPcT0','setup_main__Fv','station_main__FPcT0'):
        return 'application/engine'
    if symbol.startswith(('connection_', 'drdp_')):
        return 'transport'
    if module=='UTIL' and symbol.startswith(('mp_','rng_','hash_','cipher_','blowfish_','rijndael_')):
        return 'utility library'
    return 'unclassified export'


def read_tsv(path):
    with path.open(encoding='utf8',newline='') as f:
        yield from csv.DictReader(f,delimiter='\t',quoting=csv.QUOTE_NONE)


def get_text_bounds(data):
    shoff, = struct.unpack_from('<I',data,32)
    stride,count,idx = struct.unpack_from('<HHH',data,46)
    sections = [struct.unpack_from('<10I',data,shoff+i*stride) for i in range(count)]
    names = data[sections[idx][4]:][:sections[idx][5]]
    for s in sections:
        name = names[s[0]:names.index(0,s[0])].decode('ascii')
        if name.endswith('.text'):
            key = name.split('.')[1].upper() if name!='.text' else 'NTGUI2'
            yield s[3],s[3]+s[5],key


def layout(target):
    data = TARGETS[target].read_bytes()
    bounds = sorted(get_text_bounds(data))
    loads = segments(data)
    check(len(bounds)==len(loads), 'ELF mapping')
    result = [(start, end, module, base, loads[base]) for (start,end,module),base
              in zip(bounds,sorted(loads)) if base<=start<end<=base+len(loads[base])]
    check(len(result)==len(bounds), 'unmatched text range')
    return result


def disassembly(db, target, blocks, folder):
    stats = {m:Counter(text_words=(hi-lo)//4) for lo,hi,m,_,_ in blocks}
    it = iter(blocks)
    lo,hi,module,base,data = next(it)
    last = 0
    gaps = []
    rows = []
    def gap(a,b):
        if a < b:
            buf = data[a-base:b-base]
            gaps.append((module,f'{a:08x}',f'{b:08x}',len(buf),int(any(buf))))
            stats[module]['unlisted_nonzero_words'] += sum(v!=0 for (v,) in struct.iter_unpack('<I',buf))
    cursor = lo
    for r in read_tsv(folder/'instructions.tsv'):
        a = int(r['address'],16)
        check(a > last and a%4==0,'unexpected address order')
        last = a
        while a >= hi:
            gap(cursor,hi)
            lo,hi,module,base,data = next(it)
            cursor = lo
        check(lo<=a<hi and int(r['word'],16)==struct.unpack_from('<I',data,a-base)[0], r)
        gap(cursor,a)
        cursor = a+4
        stats[module]['instructions'] += 1
        stats[module]['delay_slots'] += int(r['delay_slot'])
        mnemonic = r['instruction'].split(' ')[0].lstrip('_').lower()
        if mnemonic in ('lq','sq','jalr','syscall','sync','cache') or mnemonic.startswith('v'):
            stats[module]['vector_mnemonics' if mnemonic.startswith('v') else mnemonic] += 1
        rows.append((target,r['address'],r['word'],r['delay_slot'],r['instruction']))
        if len(rows)>=10000:
            db.executemany('insert into ins values(?,?,?,?,?)',rows)
            rows.clear()
    db.executemany('insert into ins values(?,?,?,?,?)',rows)
    gap(cursor,hi)
    check(next(it,None) is None, 'missing text section')
    with (folder/'gaps.tsv').open('w',encoding='utf8',newline='') as f:
        out = csv.writer(f,delimiter='\t')
        out.writerow(['module','start','end_exclusive','bytes','any_nonzero'])
        out.writerows(gaps)
    db.executemany('insert into xref values(?,?,?,?)',((target,r['from'],r['to'],r['kind'])
                   for r in read_tsv(folder/'references.tsv')))
    return stats


def index_target(db,target):
    blocks = layout(target)
    code = ROOT/'decompiled'/target
    asm = ROOT/'disassembly'/target
    stats = disassembly(db,target,blocks,asm)
    for lo,hi,module,base,data in blocks:
        for pattern,encoding in [(rb'[ -~]{5,}','ascii'),(rb'(?:[ -~]\x00){5,}','utf-16-le')]:
            db.executemany('insert into literal values(?,?,?,?,?)',
                           ((target,module,f'{base+m.start():08x}',encoding,m[0].decode(encoding))
                            for m in re.compile(pattern).finditer(data,hi-base)))
    symbols = defaultdict(list)
    if target=='Frontiers':
        for r in json.loads((OUT/'linked.symbols.json').read_text('utf8')):
            if r['elf_type']==2:
                symbols[f"{r['address']:08x}"].append(r['original_name'])
    audit = json.loads((code/'quality_audit.json').read_text('utf8'))
    flags = {r['address']:r for r in audit['flagged_functions']}
    candidates = {r['address']:r for r in read_tsv(code/'functions.tsv')}
    content = (code/'decompiled.c').read_text('utf8')
    markers = list(re.finditer(r'(?m)^/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',content))
    check(len(markers)==len(candidates)==audit['pseudocode_function_sections'], 'missing decompiler sections')
    by_module = defaultdict(list)
    focus = []
    classes = Counter()
    line,cursor = 1,0
    for i,mark in enumerate(markers):
        a,name = mark.groups()
        r = candidates[a]
        module = next(m for lo,hi,m,_,_ in blocks if lo<=int(a,16)<hi)
        check(name==r['name'] and r['decompiled']=='true', 'marker/name mismatch')
        line += content.count('\n',cursor,mark.start())
        cursor = mark.start()
        body = content[cursor:markers[i+1].start() if i+1<len(markers) else None]
        by_module[module].append(body)
        if int(a,16) in (FOCUS if target=='Frontiers' else {0x100008,0x102fd0}):
            focus.append(body)
        stats[module]['functions'] += 1
        raw = symbols[a]
        category = classify(module,raw[0] if raw else '')
        classes[category] += 1
        if raw:
            stats[module]['named_by_export'] += 1
        warnings = []
        for k in audit['functions_with']:
            if flags.get(a,{}).get(k):
                warnings.append(k)
                stats[module][k] += 1
        db.execute('insert into fn values(?,?,?,?,?,?,?,?,?,?)',
                   (target,module,a,name,'|'.join(raw),category,r['body_bytes'],line,','.join(warnings),body))
    header = '/* Selected Ghidra analysis pseudocode. Inferred types and boundaries. Do not compile. */\n'
    for module,seq in {**by_module,'entry_points':focus}.items():
        (code/(module+'.c')).write_text(header+''.join(seq),encoding='utf8')
    db.executemany('insert into calls values(?,?,?)',
                   ((target,r['caller_address'],r['callee_address']) for r in read_tsv(code/'calls.tsv')))
    counts = {t:db.execute('select count(*) from '+t+' where target=?',(target,)).fetchone()[0]
              for t in ('fn','calls','ins','xref','literal')}
    return dict(elf_sha256=hashlib.sha256(TARGETS[target].read_bytes()).hexdigest(),
                counts=counts, modules=stats, name_hints=classes)


def build():
    with TemporaryDirectory(dir=OUT) as tmp:
        dbpath = Path(tmp)/'index.sqlite'
        with closing(sqlite3.connect(dbpath)) as db:
            db.executescript('''
                create table fn(target,module,address,name,raw_names,category,body_bytes integer,
                                line integer,flags,pseudocode,primary key(target,address));
                create table calls(target,caller,callee);
                create table xref(target,site,destination,kind);
                create table literal(target,module,address,encoding,value);
                create table ins(target,address,word,delay integer,assembly,primary key(target,address)) without rowid;
                create table leaf(target,module,address,name,raw_names,category,body_bytes integer,
                                  line integer,flags,pseudocode,primary key(target,address));
                create table leaf_ins(target,address,word,delay integer,assembly,primary key(target,address)) without rowid;
                create table alias(target,address,hint,basis);
                create view searchable as select * from fn union all select * from leaf;
            ''')
            summary = {t:index_target(db,t) for t in TARGETS}
            db.executescript('''
                create index callee on calls(target,callee);
                create index caller on calls(target,caller);
                create index destination on xref(target,destination);
                create index origin on xref(target,site);
                create index literals on literal(target,address);
            ''')
            query = db.execute('select target,module,address,name,raw_names,category,body_bytes,line,flags from fn order by target,address')
            with (OUT/'functions.tsv').open('w',encoding='utf8',newline='') as f:
                out = csv.writer(f,delimiter='\t')
                out.writerow([col[0] for col in query.description])
                out.writerows(query)
            check(db.execute('pragma quick_check').fetchone()[0]=='ok','bad catalog')
        dbpath.replace(DB)
    (OUT/'code.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    for target,report in summary.items():
        print(target,report['counts'],report['name_hints'])


def add_leaves(db, target, sigs):
    root = ROOT/'decompiled'/target
    bounds = layout(target)
    raw = (root/'leaves.c').read_text('utf8')
    entries = list(re.finditer(r'(?m)^/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',raw))
    accepted = {r['address']:r for r in read_tsv(root/'leaves.tsv') if r['result'] in ('bounded','warning')}
    check(len(entries)==len(accepted), 'incomplete supplemental export')
    expected = set()
    stats = Counter()
    line,previous = 1,0
    for i,m in enumerate(entries):
        addr,hint = m.groups()
        row = accepted[addr]
        a,b = int(addr,16),int(row['end_exclusive'],16)
        check(row['hint']==hint and b>a and a%4==b%4==0,'leaf range')
        body = raw[m.start():entries[i+1].start() if i+1<len(entries) else None]
        line += raw.count('\n',previous,m.start())
        previous = m.start()
        db.execute('insert into leaf values(?,?,?,?,?,?,?,?,?,?)',
                   (target,row['module'],addr,hint,'','supplemental',b-a,
                    line,row['result'],body))
        expected.update(range(a,b,4))
        stats[row['module']]+=1
    for r in read_tsv(root/'leaves_asm.tsv'):
        a = int(r['address'],16)
        expected.remove(a)
        (base,data), = [(base,d) for lo,hi,_,base,d in bounds if lo<=a<hi]
        check(struct.unpack_from('<I',data,a-base)[0]==int(r['word'],16),r)
        db.execute('insert into leaf_ins values(?,?,?,?,?)',
                   (target,r['address'],r['word'],r['delay_slot'],r['instruction']))
    check(not expected,'incomplete leaf listing')
    # Compare identical contiguous byte spans at entries, never mask immediates.
    # Counted body sizes are from Ghidra and might include disjoint ranges.
    for mod,addr,name,export,size,category in db.execute(
            'select module,address,name,raw_names,body_bytes,category from fn where target=? and body_bytes>=48',(target,)):
        a = int(addr,16)
        for lo,hi,_,base,data in bounds:
            if lo<=a and a+size<=hi:
                span = data[a-base:a-base+size]
                check(len(span)==size, 'signature size')
                digest = hashlib.sha256(span).hexdigest()
                sigs[digest].append((target,mod,addr,name,export,size,category))
    return dict(stats)


def enrich():
    summary,sigs,twins = {},defaultdict(list),[]
    with closing(sqlite3.connect(DB.as_uri()+'?mode=rw',uri=True)) as db, db:
        for t in ('leaf','leaf_ins','alias'):
            db.execute('delete from '+t)
        for target in TARGETS:
            summary[target] = add_leaves(db,target,sigs)
        check(not db.execute('select 1 from leaf_ins join ins using(target,address) limit 1').fetchone(),
              'supplement overlaps original instructions')
        for r in read_tsv(OUT/'systems_names.tsv'):
            db.execute('insert into alias values(?,?,?,?)',('Frontiers',r['address'][2:],r['inferred_alias'],r['basis']))
        for digest,group in sigs.items():
            names = {r[4] for r in group if r[4]}
            if len(names)!=1:
                continue
            origin = next(r for r in group if r[4])
            for target,mod,addr,name,export,size,category in group:
                if export or mod==origin[1]:
                    continue
                twins.append((target,mod,addr,origin[1],origin[2],size,origin[4],origin[6],digest))
                db.execute('insert into alias values(?,?,?,?)',
                           (target,addr,'similar_'+origin[4],f'{size} equal bytes at {origin[1]} {origin[2]}'))
        print('Supplemental sections',summary)
        print('Cross-module byte matches',Counter(r[1] for r in twins))
        print('Supplemental words',list(db.execute('select target,count(*) from leaf_ins group by target')))
    with (OUT/'byte_matches.tsv').open('w',encoding='utf8',newline='') as f:
        writer = csv.writer(f,delimiter='\t')
        writer.writerow(['target','module','address','named_module','named_address','size','export_hint','category','sha256'])
        writer.writerows(sorted(twins))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=['build','enrich','find','show','refs','strings','asm'])
    cli.add_argument('value',nargs='?')
    cli.add_argument('--target',choices=TARGETS,default='Frontiers')
    cli.add_argument('--limit',type=int,default=30)
    args = cli.parse_args()
    if args.action=='build':
        return build()
    if args.action=='enrich':
        return enrich()
    if not args.value or not 1<=args.limit<=1000:
        cli.error('Provide a search string or hex address and a positive limit up to 1000')
    v = args.value
    if args.action in ('refs','show','asm'):
        v = f'{int(v,16):08x}'
    queries = {
        'find':"""select module,address,name,category,line,flags,coalesce(hint,'') from searchable
                  left join alias using(target,address) where target=:t and
                  instr(lower(name||raw_names||coalesce(hint,'')),lower(:v)) order by address""",
        'show':'select pseudocode from searchable where target=:t and address=:v',
        'refs':"""select site,destination,kind from xref where target=:t and destination=:v
                  union all select caller,callee,'function edge' from calls where target=:t and callee=:v""",
        'strings':"""select l.module,l.address,l.encoding,l.value,coalesce(group_concat(x.site),'')
                     from literal l left join xref x on x.target=l.target and x.destination=l.address
                     where l.target=:t and instr(lower(l.value),lower(:v)) group by l.rowid""",
        'asm':"""select address,word,delay,assembly,'primary' from ins where target=:t and address>=:v
                 union all select address,word,delay,assembly,'supplemental' from leaf_ins
                 where target=:t and address>=:v order by address"""}
    with closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)) as db:
        for row in db.execute(queries[args.action]+' limit :n',dict(t=args.target,v=v,n=args.limit)):
            print(*row,sep='\t')


if __name__=='__main__':
    main()
