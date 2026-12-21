"""Build the RWL1 walkable-room diagnostic with the pinned local nxdk; never launches an emulator."""
from pathlib import Path
import hashlib,importlib.util,json,os,re,subprocess,sys,time
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parent;ROOT=NATIVE.parent;SDK=ROOT/'vendor/nxdk'
sys.path.insert(0,str(NATIVE/'nxdk_build'))
from build_sample import short_posix,REVISION
def load(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
image_tools=load('rwl_pe_tools',NATIVE/'ntgui_lifecycle_link/build.py')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(path,v):path.write_text(json.dumps(v,indent=2)+'\n')
SOURCES=('main.c','walk_bridge.cpp','walk_bridge.hpp','projection.hpp','inputs.cpp','inputs.hpp','assets.bin','Makefile','vs.vs.cg','vs.inl','base.ps.cg','base.inl','ps.ps.cg','ps.inl','zone.h','zone_provenance.json','zone_data.cpp','zone_vertices.bin','zone_indices.bin','zone_textures.bin','meshes.h','skin_data.h','skin_math.h','textures.h','avatar.h','host.cpp','expected.bin','trace.bin')
def main():
    assert subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()==REVISION
    inputs=json.loads((HERE/'input_manifest.json').read_text());host=json.loads((HERE/'host_verification.json').read_text());assert host['status']=='passed'
    pins={**inputs['files'],**host['files']}
    for n in SOURCES:pins[str(HERE/n)]=sha(HERE/n)
    for n in('build.py','prepare_inputs.py','prepare_zone.py','test_host.py','adapter.py'):pins[str(HERE/n)]=sha(HERE/n)
    for p,d in pins.items():assert sha(p)==d,p
    tracked_before=subprocess.check_output(['git','-C',str(SDK),'status','--porcelain','--untracked-files=no'],text=True)
    (HERE/'build.sh').write_text('#!/usr/bin/env bash\nset -euo pipefail\n: "${EQOA_NXDK_DIR:?}"\n: "${EQOA_RWL_DIR:?}"\nexport NXDK_DIR="$EQOA_NXDK_DIR"\nexport PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"\neval "$("$NXDK_DIR/bin/activate" -s)"\ncd "$EQOA_RWL_DIR"\nclang --version\nmake -j4 NXDK_DIR="$NXDK_DIR" CURDIR="$EQOA_RWL_DIR" GEN_XISO= V=1\n')
    # Header-only changes (zone.h, avatar.h) are not tracked by the generated dependency paths; always rebuild every object.
    for stale in [*HERE.glob('*.obj'),*HERE.glob('*.c.d'),*HERE.glob('*.cpp.d'),HERE/'main.exe',HERE/'main.map']:
        if stale.exists():stale.unlink()
    env=dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(SDK),EQOA_RWL_DIR=short_posix(HERE))
    start=time.time()
    r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'build.sh')],cwd=HERE,env=env,capture_output=True,text=True,timeout=600)
    (HERE/'build.log').write_text(r.stdout+r.stderr)
    tracked_after=subprocess.check_output(['git','-C',str(SDK),'status','--porcelain','--untracked-files=no'],text=True)
    assert tracked_before==tracked_after,'SDK tracked content changed'
    if r.returncode:print(r.stdout[-4000:]+r.stderr[-4000:])
    r.check_returncode()
    data=(HERE/'main.exe').read_bytes();summary=image_tools.pe(data);maptext=(HERE/'main.map').read_text();symbols={}
    for name in('_rwl_observer','_rwl_publish'):
        m=re.search(r'^\s*[0-9a-fA-F]+:[0-9a-fA-F]+\s+'+re.escape(name)+r'\s+([0-9a-fA-F]+)\b',maptext,re.M);assert m,name;symbols[name]=int(m[1],16)
    summary.update(symbols=symbols,guard=dict(address=symbols['_rwl_publish'],bytes=image_tools.read_va(data,summary,symbols['_rwl_publish'],32).hex()))
    xbe=HERE/'bin/default.xbe';assert xbe.read_bytes().find((HERE/'expected.bin').read_bytes()[:256])<0,'Expected snapshot bytes linked into target'
    for p,d in pins.items():assert sha(p)==d,p
    pins[str(HERE/'build.sh')]=sha(HERE/'build.sh')
    save(HERE/'image_inspection.json',summary)
    report=dict(status='linked_inspected',build_id='ZWL1-20260914-D',sdk_revision=REVISION,elapsed_seconds=round(time.time()-start,2),xbe_sha256=sha(xbe),xbe_bytes=xbe.stat().st_size,
        exe_sha256=sha(HERE/'main.exe'),source_pins=pins,emulator_executed=False,hardware_executed=False,
        scope='Walkable original room-206 diagnostic: sealed movement/camera update, original view/projection words, adapted nxdk sample renderer; authored pad mapping, clipping, autopilot and HUD. No rendered PS2 parity claim.')
    save(HERE/'build_report.json',report);print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
if __name__=='__main__':main()
