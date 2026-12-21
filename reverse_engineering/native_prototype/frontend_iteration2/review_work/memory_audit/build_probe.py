from pathlib import Path
import hashlib,json,os,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;M=HERE.parents[1];ROOT=M.parents[1];SDK=ROOT/'vendor/nxdk'
sys.path.insert(0,str(ROOT/'native_prototype/nxdk_build'))
from build_sample import short_posix
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_MEMORY_SDK=short_posix(SDK),EQOA_MEMORY_DIR=short_posix(HERE))
def source_hashes():
    paths=[]
    for folder in ['native','xbox','movie_source/decoder_config','movie_source/decoder_vendor/libmpeg2-0.5.1/include','movie_source/decoder_vendor/libmpeg2-0.5.1/libmpeg2']:
        paths.extend(p for p in (M/folder).glob('*') if p.suffix in ['.c','.cpp','.hpp','.h'])
    return {str(p.relative_to(M)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
sources=source_hashes()
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'build_probe.sh')],cwd=HERE,env=env,capture_output=True,text=True)
(HERE/'build_probe.log').write_text(r.stdout+r.stderr)
assert r.returncode==0,r.stdout+r.stderr
assert sources==source_hashes(),'Source changed during compile-only probe; rerun after stabilization.'
env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env['PATH']
obj=HERE/'probe.obj';b=obj.read_bytes();machine,nsecs,stamp,symoff,nsyms,opts,flags=struct.unpack_from('<HHIIIHH',b)
assert machine==0x14c
sections=[struct.unpack_from('<8sIIIIIIHHI',b,20+opts+40*i) for i in range(nsecs)]
strings=b[symoff+18*nsyms:];symindex=0;size_offset=None
while symindex<nsyms:
    name,value,sec,typ,storage,aux=struct.unpack_from('<8sIhHBB',b,symoff+18*symindex)
    if name[:4]==b'\0'*4:
        at=struct.unpack_from('<I',name,4)[0];name=strings[at:strings.index(b'\0',at)]
    else:name=name.rstrip(b'\0')
    if name==b'_audit_sizes':size_offset=sections[sec-1][4]+value
    symindex+=aux+1
assert size_offset is not None
keys=['pointer','State','Mixer','Music','Decoder','Stream','YuvFrame','mpeg2dec_t','mpeg2_decoder_t']
sizes=dict(zip(keys,struct.unpack_from('<9I',b,size_offset)))
result={'status':'COMPILED_ONLY','sizes_i386':sizes,'sources':sources,'object_sha256':hashlib.sha256(b).hexdigest()}
(HERE/'layout.json').write_text(json.dumps(result,indent=2)+'\n')
for name,path in [('probe',obj),('renderer',HERE/'renderer.obj'),('main',HERE/'main.obj'),('movie_xbox',HERE/'movie_xbox.obj')]:
    if not path.is_file():continue
    result=subprocess.run(['C:/msys64/mingw64/bin/llvm-objdump.exe','-dr','--demangle',str(path)],env=env,capture_output=True,text=True,check=True)
    (HERE/f'{name}.disassembly.txt').write_text(result.stdout)
print(json.dumps(sizes,indent=2))
