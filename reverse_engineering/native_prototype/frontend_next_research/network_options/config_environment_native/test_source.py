"""Original 67ac/682c/6c80 environment assembly over authored NET_CNF/ATTACH_CNF images versus the native component.

Every case compares the complete environment and arena, the returned word, the ordered
service/diagnostic events with their integer arguments, the classification digest and the lock word.
"""
from pathlib import Path
import hashlib,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
import source_oracle as oracle
HERE=Path(__file__).resolve().parent;rng=random.Random(0x6c8067ac);program=oracle.program()
ENV,ARENA=oracle.ENV,oracle.ARENA;RECORD=6288;MAGIC=oracle.MAGIC
NAMES=0x520000;CURSOR=0x520100
cases=[];names=[]
def image(lines,magic=True,newline=b'\n'):return (MAGIC+newline if magic else b'')+newline.join(lines)+(newline if lines else b'')
def add(name,kind,files,main=b'net:main.cnf',mode=1,base=None,debug=0,bypass=0,plain=0,cursor=CURSOR,arena_end=ARENA+0x800):
    env=bytearray(rng.randbytes(0x870));arena=bytearray(rng.randbytes(0x800))
    # Names live in the arena before the cursor; +4 points at the main name, +0 at an optional base directory.
    at=0;table=[]
    for fname,result,img in files:
        assert len(fname)<64 and len(img)<=0x800;table.append((fname,result,img))
    def place(text):
        nonlocal at;address=NAMES+at;arena[at:at+len(text)+1]=text+b'\0';at+=len(text)+1;return address
    main_address=place(main) if main is not None else 0;base_address=place(base) if base is not None else 0
    assert at<=0x100
    struct.pack_into('<8I',env,0,base_address,main_address,ARENA,cursor,arena_end,mode,rng.getrandbits(32),rng.getrandbits(32))
    struct.pack_into('<6I',env,0x20,bypass,plain,debug,rng.choice([0,1,0xfffffffe]),rng.choice([0,1,0xffffffff]),rng.choice([0,1,0xfffffffe]))
    struct.pack_into('<2I',env,0x38,rng.getrandbits(32),rng.randrange(0,100000))
    cases.append(([kind,0,0,0,0,0,0,0],bytes(env),bytes(arena),table));names.append(name)
NET_OK=[b'interface eth0 attach0 attach1',b'redial_count 3',b'chat_additional "x"']
ATT0=[b'type eth',b'dhcp 1',b'address "10.0.0.2"',b'nameserver add 1.2.3.4',b'route add default gw 10.0.0.1',b'want.mru 1500']
ATT1=[b'type ppp',b'phone_number1 "555"',b'auth_name "user"',b'log_flags phase cp',b'-dhcp']
def files(net=NET_OK,att0=ATT0,att1=ATT1,net_magic=True,att0_magic=True,att1_magic=True,extra=()):
    return [(b'net:main.cnf',None,image(net,net_magic)),(b'attach0',None,image(att0,att0_magic)),(b'attach1',None,image(att1,att1_magic))]+list(extra)
def finish(table):
    out=[]
    for fname,result,img in table:out.append((fname,(len(img) if result is None else result)&0xffffffff,img))
    while len(out)<4:out.append((b'',0xffffffff,b''))
    return out[:4]
def authored_cases():
    for mode in (1,2,0,3,0xffffffff):
        add(f'mode{mode:x}:complete',2,files(),mode=mode)
    add('net:complete',0,files());add('attach:complete',1,files(),main=b'attach0');add('attach:missing_file',1,files(),main=b'nothere')
    for debug in (0,1):
        add(f'debug{debug}:complete',2,files(),debug=debug);add(f'debug{debug}:no_colon',2,files(),main=b'main.cnf',debug=debug)
        add(f'debug{debug}:base',2,files(),base=b'net:/dir/',debug=debug);add(f'debug{debug}:missing_net',2,files(net_magic=False),debug=debug)
        add(f'debug{debug}:bad_attach0',2,files(att0_magic=False),debug=debug);add(f'debug{debug}:missing_attach1',2,files()[:2],debug=debug)
        add(f'debug{debug}:empty_net',2,files(net=[]),debug=debug);add(f'debug{debug}:empty_file',2,[(b'net:main.cnf',None,b'')],debug=debug)
        add(f'debug{debug}:read_error',2,[(b'net:main.cnf',0xfffffffd,b'')],debug=debug);add(f'debug{debug}:no_interface',2,files(net=[b'redial_count 3',b'bogus x']),debug=debug)
    for debug in (0,1):
        add(f'debug{debug}:null_main_path',2,files(),main=None,debug=debug);add(f'debug{debug}:null_attach_path',1,files(),main=None,debug=debug);add(f'debug{debug}:null_net_path',0,files(),main=None,debug=debug)
        add(f'debug{debug}:null_path_with_base',2,files(),main=None,base=b'net:/dir/',debug=debug)
    add('bypass:magicless_net',2,files(net_magic=False),bypass=1);add('bypass:magicless_all',2,files(net_magic=False,att0_magic=False,att1_magic=False),bypass=1)
    add('plain:identity_reader',2,files(),plain=0);add('plain:plain_reader',2,files(),plain=1)
    add('interfaces:two',2,files(net=[b'interface eth0 attach0 attach1',b'interface ppp0 attach1',b'redial_count 1'])[:3])
    add('interfaces:refB_empty',2,files(net=[b'interface eth0 attach0 ""']))
    add('interfaces:no_refB',2,files(net=[b'interface eth0 attach0']))
    add('interfaces:three',2,files(net=[b'interface a attach0',b'interface b attach1 attach0',b'interface c attach1']))
    add('interfaces:ref_missing_file',2,files(net=[b'interface eth0 nothere attach1']))
    add('interfaces:ref_bad_magic_first',2,files(net=[b'interface eth0 attach0 attach1'],att0_magic=False))
    add('interfaces:ref_bad_magic_second',2,files(net=[b'interface eth0 attach0 attach1'],att1_magic=False))
    add('interfaces:attach_statement_error',2,files(att0=[b'type eth',b'mtu bad',b'dhcp 1']))
    add('interfaces:attach_unknown_statements',2,files(att0=[b'type eth',b'frobnicate 1 2 3',b'zero_prefix',b'dial_cnf x']))
    add('interfaces:attach_read_error',2,files(extra=())[:2]+[(b'attach1',0xfffffff2,b'')])
    add('interfaces:attach_read_minus15',2,files()[:2]+[(b'attach1',0xfffffff1,b'')])
    # Callback sums of exactly -14/-15 from an attachment reach the original abort rule; -13 continues.
    for count in (13,14,15,16):add(f'interfaces:attach_sum_minus{count}',2,files(att0=[b'mtu bad']*count))
    add('interfaces:attach_sum_minus14_second',2,files(att1=[b'mtu bad']*14))
    add('net:sum_minus14_main',2,files(net=[b'interface eth0 attach0 attach1']+[b'redial_count bad']*14))
    add('net:statement_error',2,files(net=[b'interface eth0 attach0 attach1',b'redial_count bad']))
    add('net:interface_short',2,files(net=[b'interface eth0',b'interface e1 attach0 attach1']))
    add('net:crlf',2,[(b'net:main.cnf',None,image(NET_OK,newline=b'\r\n')),(b'attach0',None,image(ATT0,newline=b'\r\n')),(b'attach1',None,image(ATT1,newline=b'\r\n'))])
    add('net:continuation',2,files(net=[b'interface eth0 \\',b'  attach0 attach1',b'redial_count \\',b'7']))
    add('net:comments_blank',2,files(net=[b'# comment',b'',b'interface eth0 attach0 attach1  # trailing',b'   ',b'redial_count 2']))
    add('net:unterminated_last',2,[(b'net:main.cnf',None,MAGIC+b'\ninterface eth0 attach0 attach1'),(b'attach0',None,image(ATT0)),(b'attach1',None,image(ATT1))])
    add('net:overlong_line',2,files(net=[b'interface eth0 attach0 attach1',b'chat_additional "'+b'x'*1100+b'"']))
    add('net:quoted_refs',2,files(net=[b'interface "eth 0" "attach0" "attach1"']))
    add('net:escaped_ref',2,[(b'net:main.cnf',None,image([b'interface eth0 "\\x61ttach0" attach1'])),(b'attach0',None,image(ATT0)),(b'attach1',None,image(ATT1))])
    add('net:magic_only',2,[(b'net:main.cnf',None,MAGIC)])
    add('net:magic_no_newline_statement',2,[(b'net:main.cnf',None,MAGIC+b'interface eth0 attach0')]+files()[1:])
    for cursor in (0x520700,0x520790,0x5207c0,0x5207f0):add(f'arena{cursor:x}',2,files(),cursor=cursor)
    add('arena:null_cursor',2,files(),cursor=0)
    add('attach:allocation_only',1,files(),main=b'attach0',cursor=0x5207a0)
    add('attach:big',1,[(b'attach0',None,image(ATT0+ATT1+[b'route add -net 10.0.0.0 gw 10.0.0.1 netmask 255.0.0.0',b'nameserver del 8.8.8.8',b'dhcp_host_name "host"',b'lcp_timeout 30',b'want.auth chap',b'-want.accm',b'log_flags phase cp auth chat',b'phone_number9 "1"']))],main=b'attach0')
    add('attach:no_magic',1,[(b'attach0',None,image(ATT0,False))],main=b'attach0')
    add('attach:read_error',1,[(b'attach0',0xfffffffd,b'')],main=b'attach0')
def random_cases():
    net_pool=[b'interface eth0 attach0 attach1',b'interface ppp0 attach1',b'interface x attach0',b'interface y',b'redial_count 3',b'redial_interval bad',b'chat_additional "a b"',b'outside_number "9,"',b'bogus 1 2',b'-redial_count',b'zero_prefix',b'# c',b'',b'dialing_type tone',b'interface "q" attach0 "attach1"']
    att_pool=[b'type eth',b'type ppp',b'dhcp 1',b'-dhcp',b'address "10.0.0.2"',b'netmask "255.255.255.0"',b'nameserver add 1.2.3.4',b'nameserver del bad',b'route add default gw 10.0.0.1',b'route add -net 10.0.0.0 netmask 255.0.0.0',b'route del 1.2.3.4',b'phone_number1 "555"',b'phone_number "1"',b'want.mru 1500',b'-want.mru',b'want.auth chap',b'log_flags phase timer',b'mtu 1492',b'mtu bad',b'auth_name "u"',b'bogus x',b'zero_prefix',b'dial_cnf 1',b'lcp_timeout 0x10',b'force_chap_type ms-v2',b'phy_config 10_fd',b'',b'# note']
    for i in range(300):
        net=[rng.choice(net_pool) for _ in range(rng.randrange(0,7))];a0=[rng.choice(att_pool) for _ in range(rng.randrange(0,9))];a1=[rng.choice(att_pool) for _ in range(rng.randrange(0,9))]
        kind=rng.choice([2,2,2,0,1]);mode=rng.choice([1,1,1,2]);magic=rng.random()<0.9
        table=[(b'net:main.cnf',None,image(net,magic)),(b'attach0',None,image(a0,rng.random()<0.9)),(b'attach1',None,image(a1,rng.random()<0.9))]
        if rng.random()<0.15:table=table[:2]
        if rng.random()<0.1:table[1]=(b'attach0',rng.choice([0xfffffffd,0xfffffff2,0xfffffff1]),b'')
        add(f'random{i}',kind,table,main=rng.choice([b'net:main.cnf',b'net:main.cnf',b'attach0',b'main.cnf']),mode=mode,debug=int(rng.random()<0.1),bypass=int(rng.random()<0.1),plain=rng.randrange(2),cursor=rng.choice([CURSOR,CURSOR,CURSOR,0x520600,0x520780]))
authored_cases();random_cases()
inputs=bytearray();expected=bytearray();steps=0;visited=set();skipped=[]
for i,(header,env,arena,table) in enumerate(cases):
    files=finish(table)
    try:result,m=oracle.execute(header,env,arena,files,program)
    except AssertionError as error:raise RuntimeError(f'fixture {i} {names[i]}') from error
    except ValueError as error:skipped.append(dict(case=i,name=names[i],reason=str(error)));continue
    inputs+=struct.pack('<8I',*header)+env+arena
    for fname,result_word,img in files:inputs+=fname.ljust(64,b'\0')+struct.pack('<I',result_word)+img.ljust(0x800,b'\0')
    expected+=result;steps+=m.steps;visited.update(m.visited)
assert not skipped,skipped[:5]
(HERE/'inputs.bin').write_bytes(inputs);(HERE/'expected.bin').write_bytes(expected);(HERE/'fixture_names.json').write_text(json.dumps(names,indent=1)+'\n')
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-I../config_grammar_native','-I../config_callbacks_native','host.cpp','../config_loader_native/loader.cpp','-o','host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=120)
(HERE/'host_compile.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'host.exe')],input=inputs,env=env,capture_output=True,timeout=300);r.check_returncode();(HERE/'actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b) in enumerate(zip(r.stdout,expected)) if a!=b),min(len(r.stdout),len(expected)));i=at//RECORD
    report=dict(case=i,name=names[i],byte=at%RECORD,actual_header=list(struct.unpack_from('<8I',r.stdout,i*RECORD)),expected_header=list(struct.unpack_from('<8I',expected,i*RECORD)),
        actual_events=[list(struct.unpack_from('<4I',r.stdout,i*RECORD+32+16*k)) for k in range(min(128,struct.unpack_from('<I',r.stdout,i*RECORD+12)[0]))],
        expected_events=[list(struct.unpack_from('<4I',expected,i*RECORD+32+16*k)) for k in range(min(128,struct.unpack_from('<I',expected,i*RECORD+12)[0]))])
    (HERE/'first_failure.json').write_text(json.dumps(report,indent=2)+'\n');raise AssertionError(json.dumps(report)[:3000])
spans={'0x67ac':(0x67ac,128),'0x682c':(0x682c,100),'0x6c80':(0x6c80,464),'0x642c':(0x642c,896),'0x6378':(0x6378,108)}
coverage={name:dict(words=size//4,visited=sum(1 for a in range(start,start+size,4) if a in visited),unvisited=[hex(a) for a in range(start,start+size,4) if a not in visited]) for name,(start,size) in spans.items()}
pins=dict(program[2]);c=oracle.base;g=c.base
for p in [Path(__file__),HERE/'source_oracle.py',HERE/'environment.hpp',HERE/'host.cpp',c.HERE/'source_oracle.py',c.HERE/'callbacks.hpp',g.HERE/'source_oracle.py',g.HERE/'grammar.hpp',g.HERE/'original_tables.hpp',g.base.HERE/'source_oracle.py',g.base.HERE/'storage.hpp',g.base.base.HERE/'source_oracle.py',g.base.base.HERE/'strings.hpp',g.base.base.base.HERE/'source_oracle.py',g.base.base.base.HERE/'parser.hpp',HERE.parent/'config_loader_native/loader.hpp',HERE.parent/'config_loader_native/loader.cpp',g.base.base.base.SOURCE/'test_primitives.py',g.base.base.base.base.CORE]:pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(status='passed',cases=len(cases),original_instructions=steps,unique_source_words=len(visited),compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),new_span_coverage=coverage,source_pins=pins,
 scope='Original 67ac/682c/6c80 with the 642c/6378 loader, 6114 tokenizer, parser callbacks, grammar, storage, strings and allocator instructions over authored NET_CNF/ATTACH_CNF images vs the native composition. Filename resolution, readers (identity reader modelled as plain), acquire/free/release, strcmp/strncmp/printf/ctype/memset/memcpy are library fixtures. No file, identity, storage or network service.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
