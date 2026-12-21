"""Original NET_CNF/ATTACH_CNF/DIAL_CNF callbacks and the address path versus the native component.

Every case compares the complete environment and arena, the returned word, the ordered
diagnostic events with their integer arguments and the classification digest.
"""
from pathlib import Path
import hashlib,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
import source_oracle as oracle
HERE=Path(__file__).resolve().parent;rng=random.Random(0x5c4c5dd0);program=oracle.program();raw=program[1]
ENV,ARENA=oracle.ENV,oracle.ARENA;RECORD=4368
ROOT=0x520040;DIAL=0x520070;ATTACH=0x520100;OUT=0x520010
cases=[];names=[]
def build_env(tokens,ac=None,cursor=0x520300,slot10=None):
    env=bytearray(rng.randbytes(0x870));struct.pack_into('<3I',env,8,ARENA,cursor,ARENA+0x800);struct.pack_into('<I',env,0x18,ROOT)
    struct.pack_into('<2I',env,0x30,rng.choice([0,1,0xfffffffe]),rng.choice([0,1,0xffffffff]));struct.pack_into('<2I',env,0x38,rng.getrandbits(32),rng.randrange(0,100000))
    at=0x40;env[0x43f]=0
    for i,token in enumerate(tokens):
        assert at+len(token)<0x43f and i<10;env[at:at+len(token)+1]=token+b'\0';struct.pack_into('<I',env,0x844+4*i,ENV+at);at+=len(token)+1
    for i in range(len(tokens),11):struct.pack_into('<I',env,0x844+4*i,ENV+0x40+rng.randrange(0,0x3ff))  # +0x86c is the last owned word before the environment ends
    if slot10 is not None:struct.pack_into('<I',env,0x86c,slot10)
    struct.pack_into('<I',env,0x840,(len(tokens) if ac is None else ac)&0xffffffff)
    return env
def build_arena(tails):
    arena=bytearray(rng.randbytes(0x800))
    for offset,tail in ((ROOT-ARENA,tails&1),(ROOT-ARENA+0x24,tails&2),(ATTACH-ARENA+0x150,tails&4),(ATTACH-ARENA+0x158,tails&8),(DIAL-ARENA+0x1c,tails&16)):
        node=0x5200a0+offset%0x40 if tail else 0;struct.pack_into('<2I',arena,offset,node,node)
        if node:struct.pack_into('<2I',arena,node-ARENA,0,0)
    return arena
def add(name,kind,tokens=(),ac=None,cursor=0x520300,tails=0,text=None,obj=None,root=None,slot10=None,root_tail=None):
    env=build_env(list(tokens),ac,cursor,slot10);arena=build_arena(tails)
    if root is not None:
        for offset in (0,0x24):
            if root-ENV+offset+8<=0x40 or root-ENV+offset>=0x440:struct.pack_into('<2I',env,root-ENV+offset,0,0)  # never zero the line area
        struct.pack_into('<I',env,0x18,root)  # written last: a root at +0x18 points at itself
    if root_tail is not None:struct.pack_into('<I',arena,ROOT-ARENA+4,root_tail)
    if obj is not None and ENV<=obj<ENV+0x870:
        for offset in ({1:0x150,2:0x1c}[kind],{1:0x158,2:0x1c}[kind]):struct.pack_into('<2I',env,obj-ENV+offset,0,0)
    header=[kind,0,obj if obj is not None else {0:ROOT,1:ATTACH,2:DIAL,3:0}[kind],0,(ENV+0x40 if text is not None else 0),OUT,0,0]
    cases.append((header,bytes(env),bytes(arena)));names.append(name)
def statement_cases():
    NET=[[b'interface',b'a',b'b'],[b'interface',b'a',b'b',b'c'],[b'interface',b'a'],[b'interface'],[b'-interface',b'x',b'y'],[b'interface',b'"quoted name"',b'b'],[b'interface',b'a',b'"bad'],[b'interface',b'a',b'b',b'""'],[b'interface',b'a',b'b',b'"q"'],[b'interface',b'"x',b'b'],
         [b'interface',b'a',b'b',b'c',b'd'],[b'zero_prefix',b'1'],[b'-zero_prefix'],[b'zero_prefix'],[b'chat_additional',b'"x"'],[b'redial_count',b'5'],[b'-redial_count'],[b'dialing_type',b'tone'],[b'outside_number',b'"9,"'],[b'bogus',b'1'],[b'-bogus'],[b'-'],[b'interfaces',b'a',b'b'],[b'Interface',b'a',b'b'],[b'redial_interval',b'x']]
    for tokens in NET:
        for tails in (0,3):add(f'net:{tokens!r}:{tails}',0,tokens,tails=tails)
        for cursor in (0x5207f0,0x5207fe,0):add(f'net_alloc{cursor:x}:{tokens!r}',0,tokens,cursor=cursor)
    for ac in (0,1,2,3,4,5,0xffffffff,0x7fffffff):add(f'net_ac{ac:x}',0,[b'interface',b'a',b'b',b'c'],ac=ac)
    ATT=[[b'phone_number',b'"123"'],[b'phone_number0',b'"1"'],[b'phone_number9',b'"x"'],[b'phone_number5'],[b'phone_number55',b'"1"'],[b'phone_numberx',b'"1"'],[b'phone_number\xff',b'"1"'],[b'-phone_number3'],[b'-phone_number'],[b'phone_number_',b'"1"'],[b'phone_numbe',b'"1"'],[b'phone_number',b'"bad'],[b'phone_number',b'plain'],[b'-phone_number9',b'"z"'],
         [b'nameserver',b'add',b'10.0.0.1'],[b'nameserver',b'del',b'1.2.3.4'],[b'nameserver',b'add',b'bad'],[b'nameserver',b'add'],[b'nameserver',b'zzz',b'1.2.3.4'],[b'-nameserver',b'add',b'1.2.3.4'],[b'nameserver',b'add',b'1.2.3.4',b'extra'],[b'nameserver',b'add',b'0x7f000001'],[b'nameserver',b'del',b''],
         [b'route',b'add',b'default'],[b'route',b'add',b'-net',b'10.0.0.0',b'gw',b'10.0.0.1',b'netmask',b'255.0.0.0'],[b'route',b'add',b'-host',b'1.2.3.4'],[b'route',b'del',b'1.2.3.4'],[b'route',b'add'],[b'route',b'add',b'-net'],[b'route',b'add',b'-host'],[b'route',b'add',b'1.2.3.4',b'gw'],[b'route',b'add',b'1.2.3.4',b'gw',b'x.y'],
         [b'route',b'add',b'1.2.3.4',b'netmask',b'255.255.255.0',b'gw',b'1.1.1.1'],[b'route',b'add',b'1.2.3.4',b'foo',b'bar'],[b'route',b'add',b'1.2.3.4',b'gw',b'1.1.1.1',b'netmask'],[b'route',b'zzz',b'x'],[b'-route',b'add',b'x'],[b'route',b'add',b'bad'],[b'route',b'del',b'-net',b'default',b'netmask',b'bad'],[b'route',b'add',b'-host',b'default',b'gw',b'1.2.3.4',b'gw',b'5.6.7.8'],[b'route',b'add',b'-net',b'-host',b'1.2.3.4'],
         [b'zero_prefix'],[b'dial_cnf',b'x'],[b'-dial_cnf'],[b'-zero_prefix',b'1'],[b'type',b'eth'],[b'dhcp',b'1'],[b'want.mru',b'1500'],[b'-want.mru'],[b'mtu',b'bad'],[b'bogus',b'a'],[b'-'],[b'log_flags',b'phase',b'timer'],[b'address',b'"10.0.0.2"'],[b'phy_config',b'tx_fd']]
    for tokens in ATT:
        for tails in (0,12):add(f'attach:{tokens!r}:{tails}',1,tokens,tails=tails)
        for cursor in (0x5207f0,0x5207fe,0):add(f'attach_alloc{cursor:x}:{tokens!r}',1,tokens,cursor=cursor)
    for ac in (0,1,2,3,4,6,8,10,0xffffffff,0x80000000):
        for tokens in ([b'nameserver',b'add',b'1.2.3.4'],[b'route',b'add',b'-net',b'1.2.3.4',b'gw',b'5.6.7.8',b'netmask',b'255.255.0.0'],[b'phone_number1',b'"5"'],[b'type',b'eth']):
            if ac>10 and ac<0xffffffff and tokens[0]==b'route':continue
            add(f'attach_ac{ac:x}:{tokens!r}',1,tokens,ac=ac)
    DIALS=[[b'dialing_type_string',b'"a"'],[b'dialing_type_string',b'"a"',b'"b"'],[b'dialing_type_string',b'"a"',b'"b"',b'"c"'],[b'dialing_type_string',b'"a"',b'"b"',b'"c"',b'"d"'],[b'dialing_type_string'],[b'-dialing_type_string',b'"a"'],[b'dialing_type_string',b'"bad'],[b'dialing_type_string',b'"a"',b'"bad'],[b'dialing_type_string',b'"a"',b'"b"',b'"bad'],[b'dialing_type_string',b'plain',b'"b"'],
           [b'chat_init',b'"x"'],[b'redial_string',b'"y"'],[b'-chat_dial'],[b'chat_answer'],[b'bogus'],[b'-bogus',b'1'],[b'-'],[b'dialing_type_strings',b'"a"']]
    for tokens in DIALS:
        for tails in (0,16):add(f'dial:{tokens!r}:{tails}',2,tokens,tails=tails)
        for cursor in (0x5207f0,0x5207fe,0):add(f'dial_alloc{cursor:x}:{tokens!r}',2,tokens,cursor=cursor)
    for ac in (0,1,2,3,4,5,0xffffffff):add(f'dial_ac{ac:x}',2,[b'dialing_type_string',b'"a"',b'"b"',b'"c"',b'"d"'],ac=ac)
def address_cases():
    texts=[b'',b' ',b'1',b'1.2',b'1.2.3',b'1.2.3.4',b'1.2.3.4.5',b'256.1.1.1',b'1.256.1.1',b'1.1.256.1',b'1.1.1.256',b'255.255.255.255',b'0.0.0.0',b'0x7f.1',b'0177.0.0.1',b'0x',b'0X10.1',b'0x.1',b'08',b'09.1',b'1.2.3.4 ',b'1.2.3.4x',b'1..2',b'.1',b'4294967296',b'4294967295',b'0xffffffff',b'0x100000000',b'1.65536',b'1.65535',b'1.2.65536',b'1.2.65535',b'1.16777216',b'1.16777215',b'a',b'A',b'g',b'1.2.3.4.',b'1.2.3.',b'1.2.',b'1.',b'  ',b'1 2',b'0xG',b'0x1G',b'0',b'00',b'0x0',b'077777777777',b'0xabcdef',b'0xABCDEF',b'0xabcdefg',b'1.2.3.4\t',b'-1',b'+1',b'1.-2',b'\xff',b'1\xff',b'12345678901234567890',b'1.2.3.4 trailing',b'999.999.999.999',b'0400.1.1.1']
    for text in texts:
        for _ in range(2):add(f'address:{text!r}',3,[text],text=text)
    add('address:null',3,[b'x']);add('address:null2',3,[b'1.2.3.4'])
    atoms=[b'0',b'1',b'7',b'8',b'9',b'a',b'f',b'A',b'F',b'g',b'x',b'X',b'.',b' ',b'-',b'255',b'256',b'0x',b'\xff']
    for _ in range(300):add(f'address_random:{len(cases)}',3,[b''.join(rng.choice(atoms) for _ in range(rng.randrange(0,14)))],text=b'')
    pool=[b'interface',b'phone_number3',b'nameserver',b'route',b'add',b'del',b'-net',b'-host',b'gw',b'netmask',b'default',b'1.2.3.4',b'bad',b'"q"',b'"bad',b'type',b'eth',b'zero_prefix',b'dial_cnf',b'dialing_type_string',b'chat_init',b'-',b'0x7f000001',b'want.mru',b'1500']
    for _ in range(500):
        kind=rng.choice([0,1,1,1,2]);tokens=[rng.choice(pool)]+[rng.choice(pool) for _ in range(rng.randrange(0,7))]
        if rng.randrange(4)==0:tokens[0]=b'-'+tokens[0]
        add(f'random{kind}:{len(cases)}',kind,tokens,cursor=rng.choice([0x520300,0x520300,0x5207f0,0]),tails=rng.choice([0,31]))
def environment_object_cases():
    # Objects and the NET root inside the environment: typed stores and list links alias the token pointers and count.
    for tokens in ([b'interface',b'a',b'b'],[b'interface',b'a',b'b',b'c'],[b'redial_count',b'7'],[b'chat_additional',b'"x"'],[b'bogus',b'1'],[b'interface',b'a']):
        for root in (0x510800,0x510818,0x510700):add(f'env_root{root:x}:{tokens!r}',0,tokens,root=root)
    for tokens in ([b'phone_number3',b'"5"'],[b'-phone_number9'],[b'nameserver',b'add',b'1.2.3.4'],[b'route',b'add',b'-host',b'1.2.3.4',b'gw',b'2.2.2.2'],[b'type',b'eth'],[b'want.mru',b'1500'],[b'bogus',b'z'],[b'mtu',b'1492'],[b'log_flags',b'phase']):
        for obj in (0x510600,0x5106e0,0x510708):
            if obj==0x510708 and len(tokens)>5:continue  # its list words would zero the sixth token pointer
            add(f'env_attach{obj:x}:{tokens!r}',1,tokens,obj=obj)
    for tokens in ([b'dialing_type_string',b'"a"',b'"b"',b'"c"'],[b'dialing_type_string',b'"a"',b'"b"'],[b'dialing_type_string',b'"a"'],[b'chat_init',b'"q"'],[b'bogus']):
        for obj in (0x510700,0x510820,0x510810,0x51083c,0x510840):add(f'env_dial{obj:x}:{tokens!r}',2,tokens,obj=obj)
    # The NET root pointer aliasing its own list words, and a list tail equal to the root pointer word.
    for tokens in ([b'interface',b'a',b'b'],[b'interface',b'a',b'b',b'c']):
        add(f'env_root_self:{tokens!r}',0,tokens,root=0x510018);add(f'root_tail_env18:{tokens!r}',0,tokens,root_tail=0x510018)
    # Route option pairs whose key is the last owned pointer slot: the original never reads the value slot for an unknown key.
    for ac in (11,12,13):
        for prefix in (b'-net',b'-host'):
            add(f'route_slot10_{ac}:{prefix!r}',1,[b'route',b'add',prefix,b'1.2.3.4',b'gw',b'1.1.1.1',b'netmask',b'2.2.2.2',b'foo',b'bar'],ac=ac,slot10=ENV+0x40+0x1e)
            add(f'route_slot10_default_{ac}:{prefix!r}',1,[b'route',b'add',prefix,b'default',b'foo',b'bar',b'gw',b'1.1.1.1',b'x',b'y'],ac=ac,slot10=ENV+0x40+0x1a)
statement_cases();address_cases();environment_object_cases()
inputs=bytearray();expected=bytearray();steps=0;visited=set();skipped=[]
for i,(header,env,arena) in enumerate(cases):
    try:result,m=oracle.execute(header,env,arena,program)
    except AssertionError as error:raise RuntimeError(f'fixture {i} {names[i]}') from error
    except ValueError as error:skipped.append(dict(case=i,name=names[i],reason=str(error)));continue
    inputs+=struct.pack('<8I',*header)+env+arena;expected+=result;steps+=m.steps;visited.update(m.visited)
assert not skipped,skipped[:5]
(HERE/'inputs.bin').write_bytes(inputs);(HERE/'expected.bin').write_bytes(expected);(HERE/'fixture_names.json').write_text(json.dumps(names,indent=1)+'\n')
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-I../config_grammar_native','host.cpp','-o','host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=60)
(HERE/'host_compile.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'host.exe')],input=inputs,env=env,capture_output=True,timeout=120);r.check_returncode();(HERE/'actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b) in enumerate(zip(r.stdout,expected)) if a!=b),min(len(r.stdout),len(expected)));i=at//RECORD
    report=dict(case=i,name=names[i],byte=at%RECORD,input_header=cases[i][0],actual_header=list(struct.unpack_from('<8I',r.stdout,i*RECORD)),expected_header=list(struct.unpack_from('<8I',expected,i*RECORD)),
        actual_events=list(struct.unpack_from('<32I',r.stdout,i*RECORD+32)),expected_events=list(struct.unpack_from('<32I',expected,i*RECORD+32)))
    (HERE/'first_failure.json').write_text(json.dumps(report,indent=2)+'\n');raise AssertionError(report)
spans={'0x5c4c':(0x5c4c,388),'0x5dd0':(0x5dd0,552),'0x5ff8':(0x5ff8,284),'0x4e7c':(0x4e7c,236),'0x4f68':(0x4f68,244),'0x505c':(0x505c,628),'0x4c28':(0x4c28,148),'0x8c4':(0x8c4,128),'0x8390':(0x8390,560)}
coverage={name:dict(words=size//4,visited=sum(1 for a in range(start,start+size,4) if a in visited),unvisited=[hex(a) for a in range(start,start+size,4) if a not in visited]) for name,(start,size) in spans.items()}
pins=dict(program[2]);g=oracle.base
for p in [Path(__file__),HERE/'source_oracle.py',HERE/'callbacks.hpp',HERE/'host.cpp',g.HERE/'source_oracle.py',g.HERE/'grammar.hpp',g.HERE/'original_tables.hpp',g.base.HERE/'source_oracle.py',g.base.HERE/'storage.hpp',g.base.base.HERE/'source_oracle.py',g.base.base.HERE/'strings.hpp',g.base.base.base.HERE/'source_oracle.py',g.base.base.base.HERE/'parser.hpp',g.base.base.base.SOURCE/'test_primitives.py',g.base.base.base.base.CORE]:pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(status='passed',cases=len(cases),original_instructions=steps,unique_source_words=len(visited),compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),new_span_coverage=coverage,source_pins=pins,
 scope='Original 5c4c/5dd0/5ff8 callbacks with 4e7c/4f68/505c statements and the 4c28/8c4/8390 address path, composed with the sealed grammar/storage/strings/parser instructions, vs complete native environment/arena, ordered diagnostics and returned words. strcmp/strncmp/printf/ctype/memset/memcpy are library fixtures. No file, profile or network service success.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
