"""Original 54b0/52d0/4cbc instruction execution versus the native grammar component.

Every case compares the complete environment and arena, the returned word, the
ordered diagnostic events with their integer arguments, the classification
digest and the 4cbc output. strcmp/printf/ctype are declared library fixtures.
"""
from pathlib import Path
import hashlib,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
import source_oracle as oracle
HERE=Path(__file__).resolve().parent;rng=random.Random(0x54b052d0);program=oracle.program();raw=program[1]
ENV,ARENA=oracle.ENV,oracle.ARENA;RECORD=4368
tables=json.loads((oracle.base.base.base.SOURCE/'grammar_tables.json').read_text())
KEYWORDS={0:[(e['type_code'],e['keyword']) for e in tables['net_cnf']['entries']],1:[(e['type_code'],e['keyword']) for e in tables['attach_cnf']['entries']],2:[(e['type_code'],e['keyword']) for e in tables['dial_cnf']['entries']]}
QUEUE={0:0x24,1:0x158,2:0x1c}
VALUES={'1':[b'0',b'1',b'255',b'256',b'0xff',b'017',b'08',b'abc',b'-1',b'4294967295',b'4294967296',b'0x'],
 '4':[b'0',b'1',b'65535',b'65536',b'0x7fffffff',b'0xffffffff',b'0100000000',b'9x',b'-5',b'',b'0X1'],
 'M':[b'1500',b'0',b'65535',b'65536',b'0x10000',b'bad',b'0777',b'-1'],'C':[b'0',b'0xffffffff',b'0x000a0000',b'nope',b'12z'],
 'A':[b'any',b'pap',b'chap',b'pap/chap',b'chap/pap',b'5',b'0x1ff',b'x',b'PAP'],'D':[b'tone',b'pulse',b'any',b'3',b'bad',b'Tone'],
 'T':[b'any',b'eth',b'ppp',b'nic',b'7',b'zz',b'0'],'P':[b'auto',b'10',b'10_fd',b'10_fd_pause',b'tx',b'tx_fd',b'tx_fd_pause',b'9',b'q',b'10_FD'],
 'c':[b'no',b'md5',b'ms',b'ms-v1',b'ms-v2',b'0x7f',b'bad',b'256',b'MD5'],'b':[b'yes',b'0',b'anything'],
 'p':[b'"quoted string"',b'plain',b'"bad',b'"\\x41\\101"',b'"a"extra',b'""',b'"\\x"',b'"\\"',b'"\x81\x40"',b'0x10'],
 'L':[b'phase',b'cp',b'auth',b'chat',b'private',b'dll',b'dump',b'timer',b'event',b'0x10',b'bad',b'7']}
FLAGS=[b'phase',b'cp',b'auth',b'chat',b'private',b'dll',b'dump',b'timer',b'event']
cases=[];names=[]
def build_env(tokens,ac=None,cursor=0x520300,line=None):
    env=bytearray(rng.randbytes(0x870));struct.pack_into('<3I',env,8,ARENA,cursor,ARENA+0x800)
    struct.pack_into('<2I',env,0x30,rng.choice([0,1,0xfffffffe]),rng.choice([0,1,0xffffffff]));struct.pack_into('<2I',env,0x38,rng.getrandbits(32),rng.randrange(0,100000))
    at=0x40;env[0x43f]=0  # the original line area always ends with the tokenizer's terminator
    for i,token in enumerate(tokens):
        assert at+len(token)<0x440 and i<10;env[at:at+len(token)+1]=token+b'\0';struct.pack_into('<I',env,0x844+4*i,ENV+at);at+=len(token)+1
    for i in range(len(tokens),10):struct.pack_into('<I',env,0x844+4*i,ENV+0x40+rng.randrange(0,0x3ff))
    struct.pack_into('<I',env,0x840,(len(tokens) if ac is None else ac)&0xffffffff)
    return env
def build_arena(obj,queue,tail=False):
    arena=bytearray(rng.randbytes(0x800))
    head=0x520030 if tail else 0;struct.pack_into('<2I',arena,queue-ARENA,head,head);struct.pack_into('<2I',arena,0x30,0,0)
    return arena
def authored_block(entries):
    block=bytearray(rng.randbytes(oracle.AUTHORED_BYTES));pool=0x200;rows=[]
    for code,offset,keyword in entries:
        if keyword is None:rows.append((code,offset,0));continue
        assert pool+len(keyword)+1<=oracle.AUTHORED_BYTES;block[pool:pool+len(keyword)+1]=keyword+b'\0';rows.append((code,offset,oracle.AUTHORED+pool));pool+=len(keyword)+1
    rows.append((0,0,0))
    for i,row in enumerate(rows):struct.pack_into('<3I',block,12*i,*row)
    return bytes(block)
def add(name,kind,tokens=(),table=1,obj=0x520100,tail=False,cursor=0x520300,ac=None,count=None,tokens_address=None,authored=None,queue=None):
    queue=queue if queue is not None else obj+QUEUE[table] if table in QUEUE else obj+0x40
    env=build_env(list(tokens),ac,cursor);arena=build_arena(obj,queue,tail) if ARENA<=queue<ARENA+0x800 else bytearray(rng.randbytes(0x800))
    if ENV<=queue<ENV+0x870:struct.pack_into('<2I',env,queue-ENV,0,0)
    block=authored if authored is not None else authored_block([])
    header=[kind,table,obj,queue,(count if count is not None else len(tokens)-1)&0xffffffff,tokens_address if tokens_address is not None else ENV+0x848,0,0]
    cases.append((header,bytes(env),bytes(arena),block));names.append(name)
def field_cases():
    for table,rows in KEYWORDS.items():
        for code,keyword in rows:
            kw=keyword.encode()
            add(f'{table}:{keyword}:alone',0,[kw],table);add(f'{table}:{keyword}:negated',0,[b'-'+kw],table)
            for value in VALUES[code]:
                add(f'{table}:{keyword}:{value!r}',0,[kw,value],table)
            add(f'{table}:{keyword}:negated_value',0,[b'-'+kw,VALUES[code][0]],table)
            add(f'{table}:{keyword}:three',0,[kw,VALUES[code][0],b'extra'],table)
            add(f'{table}:{keyword}:full_arena',0,[kw,VALUES[code][0]],table,cursor=0x5207fe)
            add(f'{table}:{keyword}:null_cursor',0,[kw,VALUES[code][0]],table,cursor=0)
    for table in (0,1,2):
        for tokens in ([b'bogus'],[b'-bogus'],[b'bogus',b'a',b'b'],[b'-'],[b'--'],[b'want.mru',b'1500'],[b'Type',b'eth'],[b'type'*3]):
            add(f'{table}:unknown:{tokens!r}',0,tokens,table);add(f'{table}:unknown_tail:{tokens!r}',0,tokens,table,tail=True)
            add(f'{table}:unknown_full:{tokens!r}',0,tokens,table,cursor=0x5207fe)
    for spec in ([b'log_flags']+list(FLAGS),[b'log_flags',b'phase',b'0x100',b'event'],[b'log_flags',b'phase',b'bad'],[b'log_flags',b'x'],[b'-log_flags',b'phase'],[b'log_flags']+[b'timer']*9,[b'log_flags',b'0x0']):
        add(f'1:{spec!r}',0,spec,1)
    for spec in ([b'want.mru',b'1500'],[b'-want.mru'],[b'allow.mru',b'1500'],[b'-allow.mru',b'x'],[b'want.accm',b'0x0'],[b'-want.accm'],[b'allow.accm',b'0xa0000'],[b'want.auth',b'chap'],[b'-want.auth'],[b'allow.auth',b'pap'],[b'-allow.auth',b'q'],[b'want.auth',b'9'],[b'allow.auth',b'zz'],[b'want.mru'],[b'want.accm'],[b'want.auth'],[b'allow.mru',b'bad']):
        add(f'1:flags:{spec!r}',0,spec,1)
    for spec in ([b'interface',b'a',b'b'],[b'phone_number',b'"1"'],[b'dialing_type_string',b'"a"']):
        for table in (0,1,2):add(f'{table}:special:{spec!r}',0,spec,table)
    for spec in ([b'type',b'eth'],[b'dhcp',b'1'],[b'address',b'"10.0.0.2"']):
        for ac in (0,1,2,3,0xffffffff,0x7fffffff):add(f'1:ac{ac}:{spec!r}',0,spec,1,ac=ac)
    for spec,obj in (([b'mtu',b'1492'],0x520000),([b'want.mru',b'1'],0x520690),([b'type',b'nic'],0x5206a0),([b'dhcp'],0x5206a0),([b'-dhcp'],0x520000),([b'allow.auth',b'chap'],0x5206a0)):
        add(f'1:object{obj:x}:{spec!r}',0,spec,1,obj=obj)
    codes=[0x31,0x34,0x41,0x43,0x44,0x4c,0x4d,0x50,0x54,0x62,0x63,0x70,0x30,0x32,0x33,0x35,0x40,0x42,0x45,0x4b,0x4e,0x4f,0x51,0x53,0x55,0x5a,0x61,0x64,0x6f,0x71,0x7f,0x80,0xff,0x100,0x10000031,0x80000031,0xffffffff]
    for code in codes:
        block=authored_block([(code,0x10,b'key'),(0x62,0x20,b'other')])
        for tokens in ([b'key'],[b'-key'],[b'key',b'1'],[b'key',b'any'],[b'key',b'phase',b'cp'],[b'key',b'"q"'],[b'other']):
            add(f'authored:{code:x}:{tokens!r}',0,tokens,3,authored=block)
    add('authored:empty',0,[b'key'],3,authored=authored_block([]));add('authored:empty_negated',0,[b'-key'],3,authored=authored_block([]))
    add('authored:first_null',0,[b'key'],3,authored=authored_block([(0x62,0,None),(0x62,4,b'key')]))
    add('authored:middle_null',0,[b'key'],3,authored=authored_block([(0x62,0,b'zzz'),(0x62,4,None),(0x62,8,b'key')]))
    add('authored:duplicate',0,[b'key',b'1'],3,authored=authored_block([(0x34,0x10,b'key'),(0x31,0x20,b'key')]))
    add('authored:empty_keyword',0,[b''],3,authored=authored_block([(0x62,0x10,b'')]),ac=1)
    add('authored:prefix',0,[b'keyx'],3,authored=authored_block([(0x62,0x10,b'key')]))
    add('authored:env_keyword',0,[b'key',b'1'],3,authored=authored_block([(0x34,0x10,b'key')]))
    # Objects inside the environment: typed stores that alias the token pointers, count and diagnostic words.
    for code,offset,tokens in ((0x43,0xd0,[b'want.accm',b'0x51004a']),(0x4d,0xd0,[b'want.mru',b'0x51004a']),(0x41,0xd0,[b'want.auth',b'0x51004a']),(0x43,0xd0,[b'want.accm',b'0x510040']),
                               (0x43,0xd4,[b'want.accm',b'0x510045']),(0x62,0xcc,[b'want.mru']),(0x34,0xd4,[b'flag',b'0x51004b']),(0x31,0xd0,[b'flag',b'0x41']),(0x70,0xd4,[b'flag',b'"x"']),
                               (0x4c,0xd0,[b'flag',b'phase',b'cp']),(0x34,0xc0,[b'flag',b'7']),(0x34,0xbc,[b'flag',b'99']),(0x44,0xd0,[b'flag',b'pulse'])):
        block=authored_block([(code,offset,b'want.accm'),(0x4d,0xd0,b'want.mru'),(0x41,0xd0,b'want.auth'),(0x62,offset,b'flag_b'),(code,offset,b'flag')])
        add(f'env_object:{code:x}:{offset:x}:{tokens!r}',0,tokens,3,obj=0x510774,authored=block,queue=0x510700)
        add(f'env_object_unknown:{code:x}:{tokens!r}',0,[b'bogus',b'x'],3,obj=0x510774,authored=block,queue=0x510700)
    for spec in ([b'log_flags',b'phase'],[b'log_flags'],[b'want.mru',b'1'],[b'want.accm',b'1'],[b'want.auth',b'pap'],[b'auth_timeout',b'1'],[b'mtu',b'1'],[b'force_chap_type',b'md5'],[b'dialing_type',b'tone'],[b'type',b'eth'],[b'phy_config',b'auto'],[b'address',b'"a"'],[b'dhcp',b'1']):
        for ac in (0,1,2,3,0xffffffff,0x80000000,0x7fffffff):
            if spec[0]==b'log_flags' and 10<ac<0xffffffff:continue
            add(f'1:ac_sweep{ac:x}:{spec!r}',0,spec,1,ac=ac)
    atoms=[b'a',b'123',b'0x1f',b'"alpha beta"',b'"#q"',b'"\\x4"',b'phase',b'any',b'eth',b'auto',b'md5',b'-',b'--',b'\xff',b'0',b'1500',b'"',b'want.mru']
    for _ in range(700):
        table=rng.choice([0,1,1,1,2,3]);rows=KEYWORDS.get(table,KEYWORDS[1])
        keyword=rng.choice([k for _,k in rows]+['bogus','type','want.mru','allow.auth']).encode()
        if rng.randrange(4)==0:keyword=b'-'+keyword
        tokens=[keyword]+[rng.choice(atoms) for _ in range(rng.randrange(0,5))]
        authored=authored_block([(rng.choice(codes),rng.choice([0,4,8,0x10,0x20]),k.encode()) for k in ['type','bogus','want.mru','key']]) if table==3 else None
        add(f'random:{len(cases)}',0,tokens,table,tail=rng.randrange(3)==0,cursor=rng.choice([0x520300,0x520300,0x5207f0,0]),authored=authored)
def defaults_cases():
    for obj in (0x520000,0x520100,0x520690,0x5206a0):
        for _ in range(4):add(f'defaults:{obj:x}',1,[],1,obj=obj)
def flags_cases():
    lists=[[],[b'phase'],FLAGS,[b'phase',b'phase'],[b'0x10'],[b'bad'],[b'phase',b'bad',b'cp'],[b'timer',b'event',b'1'],[b'Phase'],[b'x']+FLAGS[:8],[b'0']*9,FLAGS[:8]+[b'zz']]
    for tokens in lists:
        for count in {len(tokens),0,1,-1,min(len(tokens),10)}:add(f'flags:{tokens!r}:{count}',2,[b'head']+tokens,1,count=count)
    for _ in range(120):
        tokens=[rng.choice(FLAGS+[b'0x1',b'7',b'bad',b'0777',b'08']) for _ in range(rng.randrange(0,9))]
        add(f'flags_random:{len(cases)}',2,[b'head']+tokens,1,count=rng.choice([len(tokens),rng.randrange(0,10)]))
field_cases();defaults_cases();flags_cases()
inputs=bytearray(oracle.module_window(raw));expected=bytearray();steps=0;visited=set();skipped=[]
for i,(header,env,arena,block) in enumerate(cases):
    try:result,m=oracle.execute(header,env,arena,block,program)
    except AssertionError as error:raise RuntimeError(f'fixture {i} {names[i]}') from error
    except ValueError as error:skipped.append(dict(case=i,name=names[i],reason=str(error)));continue
    inputs+=struct.pack('<8I',*header)+env+arena+block;expected+=result;steps+=m.steps;visited.update(m.visited)
kept=[(h,e,a,b) for i,(h,e,a,b) in enumerate(cases) if i not in {s['case'] for s in skipped}];kept_names=[n for i,n in enumerate(names) if i not in {s['case'] for s in skipped}]
assert not skipped,skipped
(HERE/'inputs.bin').write_bytes(inputs);(HERE/'expected.bin').write_bytes(expected);(HERE/'fixture_names.json').write_text(json.dumps(kept_names,indent=1)+'\n')
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','host.cpp','-o','host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=60)
(HERE/'host_compile.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'host.exe')],input=inputs,env=env,capture_output=True,timeout=120);r.check_returncode();(HERE/'actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b) in enumerate(zip(r.stdout,expected)) if a!=b),min(len(r.stdout),len(expected)));i=at//RECORD
    report=dict(case=i,name=kept_names[i],byte=at%RECORD,input_header=kept[i][0],actual_header=list(struct.unpack_from('<8I',r.stdout,i*RECORD)),expected_header=list(struct.unpack_from('<8I',expected,i*RECORD)),
        actual_events=list(struct.unpack_from('<32I',r.stdout,i*RECORD+32)),expected_events=list(struct.unpack_from('<32I',expected,i*RECORD+32)))
    (HERE/'first_failure.json').write_text(json.dumps(report,indent=2)+'\n');raise AssertionError(report)
pins=dict(program[2])
o=oracle.base
for p in [Path(__file__),HERE/'source_oracle.py',HERE/'grammar.hpp',HERE/'host.cpp',o.HERE/'source_oracle.py',o.HERE/'storage.hpp',o.base.HERE/'source_oracle.py',o.base.HERE/'strings.hpp',o.base.base.HERE/'source_oracle.py',o.base.base.HERE/'parser.hpp',o.base.base.SOURCE/'test_primitives.py',o.base.base.base.CORE]:pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
spans={'0x54b0':(0x54b0,1948),'0x52d0':(0x52d0,148),'0x4cbc':(0x4cbc,448)}
coverage={name:dict(words=size//4,visited=sum(1 for a in range(start,start+size,4) if a in visited),unvisited=[hex(a) for a in range(start,start+size,4) if a not in visited]) for name,(start,size) in spans.items()}
report=dict(status='passed',cases=len(kept),original_instructions=steps,unique_source_words=len(visited),compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),new_span_coverage=coverage,
 module_window_sha256=hashlib.sha256(oracle.module_window(raw)).hexdigest(),source_pins=pins,
 scope='Original 54b0/52d0/4cbc plus sealed allocator/integer/quoted/storage instructions vs complete native environment/arena, ordered diagnostics and returned words. strcmp/printf/ctype are library fixtures. No file, profile or network service success.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
