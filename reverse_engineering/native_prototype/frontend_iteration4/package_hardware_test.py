"""Create a new local FRT4 package; older releases and Xbox files are untouched."""
from pathlib import Path
import hashlib,json,zipfile
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];OUTPUT=ROOT.parent/'output'
RELEASE=OUTPUT/'EQOA_Frontiers_FRT4';GAME=RELEASE/'EQOA_FRT4'
def sha(data):return hashlib.sha256(data).hexdigest()
def put(path,data):
    assert path.resolve().is_relative_to(RELEASE.resolve())
    if path.exists():assert path.read_bytes()==data,f'Refusing changed release file: {path}'
    else:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
def main():
    build=json.loads((HERE/'xbox/build_report.json').read_text());image=json.loads((HERE/'xbox/image_inspection.json').read_text())
    memory=json.loads((HERE/'performance/memory_target/verification.json').read_text())
    assert build['build_id']=='FRT4-20260911-A' and build['status']=='linked' and build['sources_unchanged_during_build']
    assert image['status']=='passed' and memory['status']=='passed' and image['xbe']==memory['xbe']==build['xbe']
    for name,digest in build['source_pins'].items():assert sha((HERE/name).read_bytes())==digest,name
    xbe=(HERE/'xbox/bin/default.xbe').read_bytes();assert sha(xbe)==build['xbe']['sha256'] and xbe[:4]==b'XBEH'
    movie=(HERE.parent/'front_end_fidelity/media_work/EQOA.PSS').read_bytes()
    assert len(movie)==96026628 and sha(movie)=='0c79276f2aa9108d5bae2c97d5ddd4ff22c0889a797764287671d320105899ac'
    put(GAME/'default.xbe',xbe);put(GAME/'movies/eqoa.pss',movie)
    readme=f'''EQOA FRONTIERS - FRT4 ORIGINAL XBOX HARDWARE TEST
Build: {build['build_id']}
XBE SHA256: {sha(xbe)}

Copy the complete EQOA_FRT4 folder to a new Xbox hard-drive folder, then
launch its default.xbe. For your existing arrangement this can be
/E/EQOA_FRT4. Keep movies/eqoa.pss in its supplied subfolder.
Keep FRT3 for comparison; no console files were changed by these tools.

FRT4 addresses the remaining menu/movie lag and missing report:
 - Optimized x86 memory copying/clearing replaces the slow linked SDK loops.
 - Active audio mixing and movie color conversion do less repeated work.
 - Paths come from the actual loaded XBE directory, without relying on D:.
 - Optional diagnostics show timing and log failures directly on screen.
The code/build/host tests pass. Xbox performance still needs your run.

TEST AND REPORT
1. Launch, accept the EULA, watch the intro, and check title/Options response.
2. At a MENU, hold Back and press Start to open diagnostics.
   Left/Right switches pages. Back+Start closes it; release both buttons.
   Page 1 shows timing and the last movie result. UI samples freeze while
   the panel is open. Page 2 shows the full attempted log path and errors.
3. Retrieve EQOA_RUN.TXT from this SAME game folder before another launch.
   If launched from /E/EQOA_FRT4, look for /E/EQOA_FRT4/EQOA_RUN.TXT.
   A new launch replaces the log. If absent, send a picture of page 2;
   a picture of page 1 also helps diagnose any remaining lag.

NORMAL CONTROLS
Legal: wait, or press Start after five seconds to shorten the final wait.
EULA: Up/Down scroll; Right selects I Accept; A confirms. Default is Decline.
Movie: A or Start skips. Diagnostics are a menu-only test interface.
Title: Left/Right selects; A activates. Start alone has no title action.
Options: original mapped controls; Xbox A/B prompts.

Original resolution, game assets, normal menu layout, audio values and timing
policy are preserved. This remains an unfinished 1:1 port: generic movie/IPU
arithmetic, physical timing/scanout/audio, official button-image provenance,
and original Play/network/gameplay services still have documented gaps.
No invented successful login or substitute game screen is added.

LOCAL FILES
The app writes only EQOA_RUN.TXT and EQOA_SAVE/game.opt + session.id inside
its actual launched folder. A new folder starts with fresh options. A
read-only or failing filesystem is reported, without writing a fallback path.

SOURCE
{HERE}
EQOA_Frontiers_FRT4_Source.zip stays on the PC. It includes frontend source
and verification records; building uses the pinned nxdk and prior recovery
workspace. BUILD_INFO.json records source/object/dependency and XBE checks.
LICENSES contains reference attribution. Original game data is from your ISO.
'''
    put(GAME/'README.txt',readme.encode())
    put(GAME/'BUILD_INFO.json',(json.dumps({'build':build,'inspection':image,'memory_link':memory,'movie':{'bytes':len(movie),'sha256':sha(movie)},'target_run_observed':False},indent=2)+'\n').encode())
    put(GAME/'LICENSES/libmpeg2.txt',(HERE/'movie_source/decoder_vendor/libmpeg2-0.5.1/COPYING').read_bytes())
    put(GAME/'LICENSES/libmpeg2_local_changes.txt',(HERE/'movie_source/decoder_vendor/LOCAL_CHANGES.md').read_bytes())
    put(GAME/'LICENSES/IPU_SPU_GPLv3.txt',(HERE/'movie_source/audio_evidence/COPYING.GPLv3').read_bytes())
    put(GAME/'LICENSES/reference_notes.txt',b'libmpeg2 retains upstream GPL-2.0-or-later notices and documented local failure guards.\nIPU/SPU reference adaptations retain GPL-3.0-or-later notices. See source headers for authors.\nOriginal game data is from the supplied disc and is not relicensed.\nThe source-built SDK dependency revisions are pinned in BUILD_INFO.json.\n')
    files=[{'path':p.relative_to(GAME).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(GAME.rglob('*')) if p.is_file()]
    put(GAME/'SHA256SUMS.txt',''.join(f"{r['sha256']}  {r['path']}\n" for r in files).encode())
    sources=set();allowed={'.cpp','.hpp','.c','.h','.py','.sh','.md','.json','.tsv','.csv','.ac','.am','.in'}
    for directory in ('native','assets','xbox','movie_source','startup_source','startup_assets','controller_source','gs_source','audio_source','storage_source','transition_source','tests','performance'):
        for p in (HERE/directory).rglob('*'):
            if not p.is_file():continue
            if any(part in ('objects','host','host_test','decoder_target','target','__pycache__','bin') or part.endswith('_host') for part in p.relative_to(HERE).parts):continue
            if p.suffix.lower() in allowed or p.name in ('COPYING','AUTHORS','README','COPYING.GPLv3','COPYING.GPL-3.0'):sources.add(p)
    for name in ('README.md','HANDOFF_CURRENT.md','test_runtime.py','runtime_test.cpp','host_memory.py','package_hardware_test.py','checkpoint_candidate.py'):sources.add(HERE/name)
    sources.update((HERE/'review_work').glob('SOURCE_AGENT_REVIEW.*'))
    # Compact records from this candidate's actual runs, without executables/media.
    for directory in ('host_test','tests/runtime_flow_host','tests/startup_runtime_host','xbox/tests/run_log_host','xbox/tests/movie_binding_host','xbox/tests/diagnostics_host','movie_source/decoder_host','movie_source/playback_host','movie_source/frame_csc/host','performance/memory_host','performance/audio_active_host'):
        sources.update((HERE/directory).glob('*.json'))
    sources.update((HERE.parent/'front_end_fidelity/native').glob('title_*.hpp'));sources.update((HERE.parent/'front_end_fidelity/native').glob('title_*.cpp'))
    sources.add(HERE.parent/'frontend_runtime/assets/assets.hpp')
    archives=[]
    for path,entries in ((OUTPUT/'EQOA_Frontiers_FRT4_Source.zip',[(p,p.relative_to(ROOT).as_posix()) for p in sorted(sources)]),
                         (OUTPUT/'EQOA_Frontiers_FRT4.zip',[(p,p.relative_to(RELEASE).as_posix()) for p in sorted(GAME.rglob('*')) if p.is_file()])):
        assert not path.exists(),f'Refusing existing archive: {path}'
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p,name in entries:z.write(p,name)
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            for p,name in entries:assert sha(z.read(name))==sha(p.read_bytes()),name
        archives.append({'path':str(path),'bytes':path.stat().st_size,'sha256':sha(path.read_bytes())})
    report={'build_id':build['build_id'],'game_directory':str(GAME),'files':files,'source_snapshot_files':len(sources),'source_archive':archives[0],'archive':archives[1],'all_archived_files_verified':True,'target_deployed':False,'target_executed':False}
    (HERE/'hardware_package.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2))
if __name__=='__main__':main()
