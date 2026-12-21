"""Compile the ordinary glyph stream for Xbox without linking or executing."""
from pathlib import Path
import hashlib,importlib.util,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 spec=importlib.util.spec_from_file_location('glyph_sample_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
 revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip();assert revision==paths.REVISION
 files=[HERE/'stream.hpp',HERE/'stream.cpp',HERE/'compile_target.sh',Path(__file__),HERE.parent/'font_native/font.hpp',HERE.parent/'font_geometry/geometry.hpp',SDK/'lib/pdclib/platform/xbox/include/math.h',SDK/'lib/pdclib/platform/xbox/functions/math/fpclassify.c'];pins={str(p.relative_to(ROOT)):sha(p)for p in files}
 env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_GLYPHSDK=paths.short_posix(SDK),EQOA_GLYPHROOT=paths.short_posix(HERE))
 out=HERE/'target';out.mkdir(exist_ok=True)
 result=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,cwd=HERE,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60);(out/'compile.log').write_text(result.stdout);result.check_returncode()
 assert all(sha(ROOT/p)==s for p,s in pins.items())
 env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');obj=out/'stream.obj';assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c
 read=subprocess.run(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(obj)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True);(out/'stream.readobj.txt').write_text(read.stdout)
 symbols=[]
 for symbol in read.stdout.split('  Symbol {')[1:]:
  if 'Section: IMAGE_SYM_UNDEFINED' in symbol:symbols.append(next(line.strip()[6:]for line in symbol.splitlines()if line.strip().startswith('Name: ')))
 usage=[]
 for p in out.glob('*.su'):
  for line in p.read_text().splitlines():
   fields=line.split('\t');assert len(fields)==3;usage.append(dict(function=fields[0],bytes=int(fields[1]),kind=fields[2]))
 assert usage and max(r['bytes']for r in usage)<=2048 and all(r['kind']=='static'for r in usage)
 assert all(s in('__fltused','_memcpy','_memset','___fpclassifyf')or 'network_font_native' in s for s in symbols),symbols
 report=dict(status='compiled',sdk_revision=revision,machine='I386',object_bytes=obj.stat().st_size,object_sha256=sha(obj),source_pins=pins,undefined_symbols=symbols,per_function_stack=usage,maximum_static_frame_bytes=max(r['bytes']for r in usage),linked=False,xbe_created=False,target_executed=False,scope='Original ordinary glyph-stream production object; frozen PF decoder remains a linked dependency. Upload scratch is caller-owned8192 bytes. Individual static frames are not full-call-chain stack or PS2 equivalence.')
 (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
