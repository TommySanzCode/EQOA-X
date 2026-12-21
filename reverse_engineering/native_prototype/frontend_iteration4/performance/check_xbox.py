from pathlib import Path
import hashlib,json,os,re,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;M=HERE.parent;ROOT=M.parents[1];SDK=ROOT/'vendor/nxdk'
sys.path.insert(0,str(ROOT/'native_prototype/nxdk_build'))
from build_sample import short_posix
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_PERF_SDK=short_posix(SDK),EQOA_PERF_DIR=short_posix(HERE))
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'build_xbox.sh')],env=env,capture_output=True,text=True);(HERE/'xbox_compile.log').write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env['PATH']
result={'status':'COMPILE_ONLY_PASS','target_execution':False,'units':{}}
for name in ['renderer','reference','codegen']:
    obj=HERE/f'{name}_i386.obj'
    r=subprocess.run(['C:/msys64/mingw64/bin/llvm-objdump.exe','-dr','--demangle',str(obj)],env=env,capture_output=True,text=True,check=True)
    (HERE/f'{name}_i386.disassembly.txt').write_text(r.stdout)
    opcode_lines=[l for l in r.stdout.splitlines() if re.match(r'^\s+[0-9a-f]+:',l)]
    divisions=[];function=''
    for line in r.stdout.splitlines():
        if re.match(r'^[0-9a-f]+ <',line):function=line
        if re.match(r'^\s+[0-9a-f]+:',line) and re.search(r'\b(?:[if]?div[a-z]*|vdiv[a-z]*)\b',line):divisions.append({'function':function,'instruction':line})
    calls=[l for l in r.stdout.splitlines() if 'IMAGE_REL_I386_REL32' in l]
    frames=[]
    for line in (HERE/f'{name}_i386.su').read_text().splitlines():
        symbol,size,kind=line.rsplit('\t',2);frames.append({'symbol':symbol,'bytes':int(size),'kind':kind})
    result['units'][name]={'object_sha256':hashlib.sha256(obj.read_bytes()).hexdigest(),'division_instructions':divisions,'calls':calls,'stack_frames':frames}
    if name=='codegen':assert not divisions and all('bilinear@renderer_fast@' in c for c in calls),json.dumps({'unexpected_divisions':divisions,'unexpected_calls':calls})
    if name=='renderer':assert all('Renderer::text(' in d['function'] for d in divisions),'Division outside per-text vertex preparation requires inspection'
(HERE/'xbox_codegen.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({name:{'max_stack':max(f['bytes'] for f in u['stack_frames']),'division_instructions':u['division_instructions']} for name,u in result['units'].items()},indent=2))
