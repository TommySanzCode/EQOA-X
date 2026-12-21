"""Build a small native Core resource diagnostic with pinned nxdk."""
from pathlib import Path
import hashlib, importlib.util, json, os, re, subprocess, sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent; CORE=HERE.parent; ROOT=CORE.parents[3]; SDK=ROOT/'vendor/nxdk'
def module(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,indent=2)+'\n')
image_tools=module('core_pe_tools',ROOT/'native_prototype/ntgui_lifecycle_link/build.py')
paths=module('core_build_paths',ROOT/'native_prototype/nxdk_build/build_sample.py')
assert subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()==paths.REVISION
host=json.loads((HERE/'host_verification.json').read_text());assert host['status']=='passed'
pins=dict(host['source_pins'])
for p,h in pins.items():assert sha(p)==h,p
units={'main':HERE/'main.cpp','runner':HERE/'runner.cpp','resources':CORE/'resources.cpp','lookup':CORE/'lookup.cpp'}
for p in [*units.values(),Path(__file__),HERE/'host_verification.json',ROOT/'native_prototype/ntgui_lifecycle_link/build.py',ROOT/'native_prototype/nxdk_build/build_sample.py']:
    pins[str(p)]=sha(p)
for p in image_tools.LIBS:pins[str(SDK/p)]=sha(SDK/p)
lines=['#!/usr/bin/env bash','set -euo pipefail','export NXDK_DIR="${CRS_SDK:?}"','export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"','cd "${CRS_ROOT:?}"','mkdir -p objects bin',
       'flags=(-std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage)']
for name,path in units.items():lines.append(f'nxdk-cxx "${{flags[@]}}" -MD -MF objects/{name}.d -c "{paths.short_posix(path)}" -o objects/{name}.obj')
lines.append('nxdk-link -opt:ref -opt:noicf -map:main.map -out:main.exe '+' '.join('objects/'+name+'.obj' for name in units)+' '+' '.join('"$NXDK_DIR/'+lib+'"' for lib in image_tools.LIBS))
lines.append('"$NXDK_DIR/tools/cxbe/cxbe" -OUT:bin/default.xbe "-TITLE:EQOA Core CRS1-20260913-A" main.exe')
script=HERE/'build.sh';script.write_text('\n'.join(lines)+'\n');pins[str(script)]=sha(script)
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',CRS_SDK=paths.short_posix(SDK),CRS_ROOT=paths.short_posix(HERE))
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(script)],env=env,cwd=HERE,text=True,capture_output=True,timeout=120)
(HERE/'build.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode()
for name in units:
    for raw in (HERE/f'objects/{name}.d').read_text().replace('\\\n',' ').split(': ',1)[1].split():
        if raw.startswith('/') and len(raw)>2 and raw[2]=='/':raw=raw[1]+':'+raw[2:]
        p=Path(raw);p=(p if p.is_absolute() else HERE/p).resolve(strict=True);pins[str(p)]=sha(p)
assert all(sha(p)==h for p,h in pins.items())
binary=(HERE/'main.exe').read_bytes();summary=image_tools.pe(binary);maptext=(HERE/'main.map').read_text();symbols={}
for name in ('_crs_observer','_crs_publish'):
    match=re.search(r'^\s*[0-9a-fA-F]+:[0-9a-fA-F]+\s+'+re.escape(name)+r'\s+([0-9a-fA-F]+)\b',maptext,re.M);assert match;symbols[name]=int(match[1],16)
assert binary.find((CORE/'original_lookup.bin').read_bytes())<0,'Expected lookup records linked into target'
frames=[]
for p in (HERE/'objects').glob('*.su'):
    for line in p.read_text().splitlines():
        name,size,kind=line.split('\t');assert kind=='static';frames.append(dict(function=name,bytes=int(size)))
assert frames and max(f['bytes'] for f in frames)<=512
image_bytes=max(s['address']+s['virtual_bytes'] for s in summary['sections'])-summary['image_base']
assert image_bytes+1690676+summary['stack_reserve']+640*480*4<8*1024*1024
summary.update(symbols=symbols,guard=dict(address=symbols['_crs_publish'],bytes=image_tools.read_va(binary,summary,symbols['_crs_publish'],32).hex()),per_function_stack=frames)
save(HERE/'image_inspection.json',summary)
report=dict(status='linked_inspected',build_id='CRS1-20260913-A',xbe_sha256=sha(HERE/'bin/default.xbe'),xbe_bytes=(HERE/'bin/default.xbe').stat().st_size,
            source_pins=pins,sdk_revision=paths.REVISION,loader_image_bytes=image_bytes,output_arena_bytes=1690676,
            maximum_static_frame_bytes=max(f['bytes'] for f in frames),emulator_executed=False,
            scope='Native resource initialization and lookup outputs; immutable table is an original-derived asset, expected lookup records are not linked. Post-main arena; no complete menu claim.')
save(HERE/'build_report.json',report)
print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
