"""Offline cross-reference of the pinned trees, retail menu table and Build 14a."""
import ast, collections, csv, hashlib, importlib, json, os, re, subprocess, sys
from pathlib import Path
Q=Path(__file__).resolve().parent
X=Q.parent
BASE=X.parent
OUT=Q/'reference14'
OUT.mkdir(exist_ok=True)
sys.path[:0]=[str(Q/'runs/audit14-libs'),str(X/'server')]
from tree_sitter import Parser, Language
import build_world
from prepare import SERVER
PS=X/'references/eqoa-decomp'
RS=X/'references/eqoa-rust-client-vanilla'
GO=X/'server/local/eqoa-server'
APP=RS/'crates/eqoa/src'
LEDGER=json.loads((Q/'runs/boot-focus/fix14a/records/client.json').read_text())
trees={'PS2':PS,'Rust':RS,'World':GO,'Console':X/'src','Listener':X/'host/src','Bridge':X/'server/bridge'}
def rel(p):return p.relative_to(BASE).as_posix()
def lines(p):return p.read_text(encoding='utf8',errors='replace').splitlines()
def write(name,cols,rows):
    with (OUT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(cols.split())
        for row in rows:w.writerow(["'"+v if isinstance(v,str) and v.startswith(('=','-','+','@')) and not re.fullmatch(r'-?\d+',v) else v for v in row])
def sha(b):return hashlib.sha256(b).hexdigest()
def where(p,needle):
    return next((rel(p)+':'+str(i) for i,l in enumerate(lines(p),1) if needle in l),'')
def key(s):return re.sub('[^a-z0-9]','',s.lower())
def paths():
    for role,root in trees.items():
        for path in sorted(root.rglob('*')):
            if {'.git','target','__pycache__','node_modules','obj'}&set(path.relative_to(root).parts):continue
            if path.is_file() and not path.is_symlink():yield role,path
    for n in LEDGER['sources']:
        if n.startswith(('xbox/src/','xbox/vendor/','xbox/obj','xbox/validation/')):continue
        if (BASE/n).is_file():yield 'Native inputs',BASE/n
    # Include launcher, input and build support missed by the gameplay link map.
    for folder in (X,X/'boot',X/'input',X/'network',X/'server',X/'tools',X/'host'):
        for path in sorted(folder.glob('*')):
            if not path.is_file() or rel(path) in LEDGER['sources']:continue
            if path.suffix in ('.rs','.py','.h','.inc','.cpp','.hpp','.c','.ps1','.cmd'):
                yield 'Xbox support',path
def deps():
    # Identify inclusion in compiled dependency graphs separately from similar names.
    rust=(Q/'runs/cargo-offline/release/session.d').read_text().replace('\\ ','_').replace('\\','/')
    rust={s.split('eqoa-rust-client-vanilla/')[-1] for s in rust.split() if 'eqoa-rust-client-vanilla/' in s}
    assert 'crates/eqoa/src/attackclock.rs' in rust
    go,env=build_world.tools(False,True)
    patch=build_world.overlay(GO,True)
    g=subprocess.check_output([go,'list','-deps','-overlay='+str(patch),'-mod=readonly','-buildvcs=false',
        '-f','{{if .Module}}{{if .Module.Main}}{{.Dir}}|{{join .GoFiles ","}}{{end}}{{end}}','./cmd/gameserver'],cwd=GO,env=env,text=True)
    files=set()
    for line in g.splitlines():
        if '|' not in line:continue
        folder,names=line.split('|')
        for name in names.split(','):files.add(Path(folder)/name)
    assert GO/'internal/handlers/auction.go' in files
    changed={Path(k) for k in json.loads(Path(patch).read_text())['Replace']}
    return rust,files,changed
PARSERS={k:Parser(Language(importlib.import_module('tree_sitter_'+k).language())) for k in ['rust','cpp','c','go']}
LANG={'.rs':'rust','.c':'c','.go':'go',**{s:'cpp' for s in ('.hpp','.h','.cpp','.inc','.inl','.cc')}}
QUERIES={'rust':('function_item',),'go':('function_declaration','method_declaration'),'cpp':('function_definition',),'c':('function_definition',)}
def signature(n,lang):
    if lang not in ('cpp','c'):return n.child_by_field_name('name')
    d=n.child_by_field_name('declarator')
    while d and d.type not in ('identifier','field_identifier','qualified_identifier','operator_name','destructor_name','type_identifier'):
        d=d.child_by_field_name('declarator')
    return d
def scan(p,b):
    if p.suffix=='.py':
        try:
            mod=ast.parse(b,filename=str(p))
        except (SyntaxError,ValueError):return 'Python parse warning',[]
        return 'Python',[(n.name,n.lineno,n.end_lineno) for n in ast.walk(mod) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
    # Declaration indexes for shader, web and database sources. These are line
    # hints only, kept separate from callable definitions and name comparisons.
    if p.suffix in ('.js','.sql','.wgsl','.vsm','.sh','.html'):
        return 'declarations',[]
    l=LANG.get(p.suffix)
    if l is None:return 'inventory',[]
    if p.name=='combat_art.hpp':return 'generated pixels',[]
    tree=PARSERS[l].parse(b)
    stack=[tree.root_node];defs=[]
    while stack:
        n=stack.pop()
        if n.type in QUERIES[l]:
            sym=signature(n,l)
            if sym and len(sym.text)<256:defs.append((sym.text.decode('utf8','replace'),n.start_point.row+1,n.end_point.row+1))
            continue
        if n.type in ('initializer_list','array_expression','literal_value','function_body','field_initializer_list','preproc_def'):continue
        stack.extend(reversed(n.named_children))
    return l+(' recovery' if tree.root_node.has_error else ''),defs
def audit():
    rust,go,changes=deps()
    refs=[];definitions=[];names=collections.defaultdict(list);headings={};errors=[]
    for role,p in paths():
        data=p.read_bytes();h=sha(data);n=rel(p)
        source,functions=scan(p,data)
        direct=''
        if role=='Rust' and p.relative_to(RS).as_posix() in rust:direct='session.d'
        if role=='World' and p in go:direct='Go overlay' if p in changes else 'Go build'
        if role in ('Console','Native inputs') and n in LEDGER['sources']:
            direct='XBE input' if h==LEDGER['sources'][n] else 'changed since build'
        if role=='Console' and not direct:direct='outside XBE ledger'
        if role=='Xbox support':direct='platform and build support'
        if role=='Listener':direct='listener or tools'
        if role=='Bridge':direct='world bridge'
        if role in ('PS2','Rust','World') and not direct:direct='no direct inclusion recorded'
        if p.name.endswith(('_test.go','_test.rs','_test.py')):direct='test source'
        if source.endswith(('warning','recovery')):errors.append(n)
        title=''
        if role in ('Rust','PS2','World'):
            for line in data[:2400].decode('utf8','replace').splitlines()[:16]:
                s=line.strip().lstrip('/! #*-').strip()
                if line.strip().startswith(('//','/*','# ')) and len(s)>15 and 'SPDX' not in s and not s.startswith(('github','Copyright','http','0x00')):title=s[:180];break
            headings[n]=title
        refs.append((role,n,h,len(data),data.count(b'\n')+(bool(data) and not data.endswith(b'\n')),source,len(functions),direct,title))
        for name,line,end in functions:
            simple=key(name.split('::')[-1])
            if role not in ('PS2','Rust','World'):names[simple].append(f'{n}:{line}')
            definitions.append((role,n,name,line,end,simple))
    print('Files',len(refs),'functions',len(definitions),'warnings',len(errors),flush=True)
    write('files','Tree File SHA256 Bytes Lines Analysis Functions Inclusion Comment',refs)
    write('functions','Tree File Symbol Line End SameNameCandidates',
        ((role,n,fn,l,end,' | '.join(names[k][:8]) if role in ('PS2','Rust','World') and len(k)>=5 else '') for role,n,fn,l,end,k in definitions))
    return refs,definitions,headings
def interfaces():
    host=X/'host/src';session=host/'bin/session.rs';net=RS/'crates/net/src/session.rs'
    scope=[session,*[host/(stem+'.rs') for stem in 'team services combat commerce market guild progress navigation climate gateway contacts barter social workshop'.split()]]
    hostlines=[(rel(p)+':'+str(i),line.split('//')[0]) for p in scope for i,line in enumerate(lines(p),1)]
    events=[];active=False;docs=[]
    for i,line in enumerate(lines(net),1):
        if line.startswith('pub enum Event {'):active=True;continue
        if not active:continue
        if line.startswith('}'):break
        if line.strip().startswith('///'):docs.append(line.strip()[3:].strip());continue
        m=re.match(r'    ([A-Z]\w+)\b',line)
        if m:
            name=m[1]
            sites=[f for f,s in hostlines if re.search(r'\bEvent::'+name+r'\b',s)]
            events.append([name,rel(net)+':'+str(i),' | '.join(sites),' '.join(docs)[:280]])
            docs=[]
    write('events','Event Definition NamedReferences ReferenceNotes',events)
    menu=[]
    src=X/'src/field.cpp';code=lines(src)
    for i,line in enumerate(lines(X/'content/menus.tsv'),1):
        group,name,msg,value,child=line.split('\t');k=int(msg,16)
        site=''
        if int(child)>=0:site=where(src,'if(it.child>=0)')
        elif 0x0b051000<=k<=0x0b05100c:site=where(src,'guild_command(it.msg')
        else:
            site=next((rel(src)+':'+str(j) for j,l in enumerate(code,1) if re.search(r'case\s+0x0*'+format(k,'x')+r'\s*:',l,re.I)),'')
        menu.append((i,group,name,'0x%08x'%k,value,child,site))
    write('menus','Row Group Label Message Parameter Child Dispatch',menu)
    opfiles=sorted((GO/'internal/protocol').glob('opcodes*.go'))
    opcodes=[];observed=collections.defaultdict(set)
    for f,line in hostlines:
        for lit in re.findall(r'(?i)\b0x([0-9a-f]{1,4})\b',line):observed[int(lit,16)].add(f)
    for p in opfiles:
        for i,s in enumerate(lines(p),1):
            m=re.match(r'\s*(?:const\s+)?(Opcode\w+)\s+(?:GameOpcode\s+)?=\s*0x(\w+)',s)
            if m:opcodes.append((m[1],'0x%04x'%int(m[2],16),rel(p)+':'+str(i),' | '.join(sorted(observed[int(m[2],16)])),s.partition('//')[2].strip()))
    write('opcodes','Name Code Definition NumericCandidates Notes',opcodes)
    print('Event gaps',*[e[0] for e in events if not e[2]],'menu gaps',*[m[2] for m in menu if not m[-1]],'opcodes',len(opcodes))
    return events,menu,opcodes

def declarations():
    rules={
        '.js':r'^\s*(?:export\s+)?(?:async\s+)?(?:function\*?|class|const|let|var)\s+([\w$]+)',
        '.html':r'^\s*(?:export\s+)?(?:async\s+)?(?:function\*?|class|const|let|var)\s+([\w$]+)',
        '.sql':r'(?i)^\s*CREATE\s+(?:UNIQUE\s+)?(?:TABLE|VIEW|INDEX|TRIGGER|FUNCTION|PROCEDURE)\s+(?:IF NOT EXISTS\s+)?[^\w]*([\w.]+)',
        '.wgsl':r'^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:fn|struct|const|var(?:<[^>]+>)?)\s+(\w+)',
        '.vsm':r'^\s*([\w$.]+)\s*:',
        '.sh':r'^\s*(?:function\s+)?(\w+)\s*\(\s*\)\s*\{'
    }
    rows=[]
    for role,p in paths():
        if p.suffix not in rules:continue
        rx=re.compile(rules[p.suffix])
        for i,l in enumerate(lines(p),1):
            if m:=rx.search(l):rows.append([role,p.suffix,m[1],rel(p),i])
    write('declarations','Tree Language Identifier File Line',rows)
    return len(rows)

if __name__=='__main__':
    refs,defs,headings=audit()
    events,menu,ops=interfaces()
    info=dict(ps2=json.loads((X/'references/eqoa-decomp.json').read_text())['commit'],rust=json.loads((X/'references/eqoa-rust-client-vanilla.json').read_text())['commit'],world=SERVER,client=LEDGER['client_sha256'])
    info.update(files=collections.Counter(x[0] for x in refs),symbols=collections.Counter(x[0] for x in defs),inclusion=collections.Counter(x[7] for x in refs),parsers=collections.Counter(x[5] for x in refs),declarations=declarations(),events=len(events),menu=len(menu),opcodes=len(ops))
    (OUT/'index.json').write_text(json.dumps(info,indent=2))
