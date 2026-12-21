"""Compile-only exact target code generation; no SDK changes or target run."""
from pathlib import Path
import hashlib,json,os,re,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=BASE.parents[1];SDK=ROOT/'vendor/nxdk'
sys.path.insert(0,str(ROOT/'native_prototype/nxdk_build'))
from build_sample import short_posix
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_AUDIO_SDK=short_posix(SDK),EQOA_AUDIO_DIR=short_posix(HERE))
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'audio_active_xbox.sh')],env=env,capture_output=True,text=True)
out=HERE/'audio_active_i386';(out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env['PATH']
report={'status':'COMPILE_ONLY_PASS','target_execution':False,'units':{}}
for name in ['current','reference']:
    obj=out/(name+'.obj')
    r=subprocess.run(['C:/msys64/mingw64/bin/llvm-objdump.exe','-dr','--demangle',str(obj)],env=env,capture_output=True,text=True,check=True)
    (out/(name+'.disassembly.txt')).write_text(r.stdout)
    frames=[]
    for line in (out/(name+'.su')).read_text().splitlines():
        symbol,size,kind=line.rsplit('\t',2);frames.append({'symbol':symbol,'bytes':int(size),'kind':kind})
    groups=re.split(r'(?=^[0-9a-f]+ <)',r.stdout,flags=re.MULTILINE)
    render=[g for g in groups if re.match(r'^[0-9a-f]+ <.*Mixer::render\(',g)]
    assert len(render)==1
    (out/(name+'.render.txt')).write_text(render[0])
    report['units'][name]={'object_sha256':hashlib.sha256(obj.read_bytes()).hexdigest(),'stack_frames':frames,
                         'render_relocations':[l.strip() for l in render[0].splitlines() if 'IMAGE_REL_' in l],
                         'render_divisions':[l.strip() for l in render[0].splitlines() if re.search(r'\b(?:[if]?div[a-z]*|vdiv[a-z]*)\b',l)]}
report['sources']={str(p.relative_to(BASE.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [BASE/'native/ui_audio.cpp',BASE.parent/'frontend_iteration3/native/ui_audio.cpp',HERE/'audio_active_i386_reference.cpp',HERE/'audio_active_xbox.sh',Path(__file__)]}
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({name:{'render_frames':[f for f in u['stack_frames'] if '?render@Mixer@' in f['symbol']], 'render_relocations':u['render_relocations'],'render_divisions':u['render_divisions']} for name,u in report['units'].items()},indent=2))
