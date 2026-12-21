"""Build the new viewer with the pinned local SDK; no download or execution."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'nxdk_build'))
from build_sample import short_posix,REVISION
SDK=HERE.parents[1]/'vendor/nxdk'


def main():
    subprocess.run([sys.executable,'-B',str(HERE/'prepare.py')],check=True)
    tracked_before=subprocess.check_output(['git','-C',str(SDK),'status','--porcelain','--untracked-files=no'],text=True)
    env=dict(os.environ)
    env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(SDK),EQOA_VIEWER_DIR=short_posix(HERE))
    cmd=['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'build.sh')]
    start=time.time()
    with (HERE/'build.log').open('w',encoding='utf-8') as log:
        result=subprocess.run(cmd,cwd=HERE,env=env,stdout=log,stderr=subprocess.STDOUT)
    tracked_after=subprocess.check_output(['git','-C',str(SDK),'status','--porcelain','--untracked-files=no'],text=True)
    report={'sdk_revision':REVISION,'command':cmd,'short_sdk_path':env['EQOA_NXDK_DIR'],
        'short_project_path':env['EQOA_VIEWER_DIR'],'exit_code':result.returncode,
        'elapsed_seconds':round(time.time()-start,2),'sdk_tracked_status_before':tracked_before,
        'sdk_tracked_status_after':tracked_after,'sdk_tracked_files_unchanged':tracked_before==tracked_after,
        'xbox_runtime_tested':False,'log':str(HERE/'build.log')}
    log_text=(HERE/'build.log').read_text()
    report.update(target='i386-pc-win32',cpu='pentium3',
        numerical_flags=['-O2','-ffp-contract=off','-msse','-mfpmath=sse'],fast_math=False,
        compiler_version_lines=log_text.splitlines()[:5],
        project_compile_commands=[line for line in log_text.splitlines() if line.startswith(('nxdk-cc ','nxdk-cxx ')) and '/XBOX_V~1/' in line],
        collision_numerical_flags=['-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-msse','-mfpmath=sse','-fno-exceptions','-fno-rtti'],
        compiler_wrapper_sha256=hashlib.sha256((SDK/'bin/nxdk-cc').read_bytes()).hexdigest(),
        source_sha256={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in
            ('prepare.py','prepare_skin.py','prepare_textures.py','prepare_world.py','prepare_collision.py','prepare_sphere.py','main.c','meshes.h','skin_data.h','skin_math.h','textures.h','world.h','base.ps.cg','Makefile','collision_bridge.cpp','collision_bridge.h','collision_segment.hpp','collision_data.h','sphere_bridge.cpp','sphere_bridge.h','sphere_helper.hpp','sphere_data.h')})
    xbe=HERE/'bin/default.xbe'
    if result.returncode==0 and xbe.exists():
        report['xbe']={'bytes':xbe.stat().st_size,'sha256':hashlib.sha256(xbe.read_bytes()).hexdigest(),'magic':xbe.read_bytes()[:4].decode('ascii')}
    (HERE/'build.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))
    assert tracked_before==tracked_after,'SDK tracked content changed'
    raise SystemExit(result.returncode)


if __name__=='__main__':main()
