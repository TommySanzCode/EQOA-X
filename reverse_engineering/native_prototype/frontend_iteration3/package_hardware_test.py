"""Package FRT3 to a new local folder; never deploy or overwrite older saves."""
from pathlib import Path
import hashlib,json,zipfile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUTPUT=ROOT.parent/'output'
RELEASE=OUTPUT/'EQOA_Frontiers_FRT3'
GAME=RELEASE/'EQOA_FRT3'
def sha(data):return hashlib.sha256(data).hexdigest()
def put(path,data):
    assert path.resolve().is_relative_to(RELEASE.resolve())
    if path.exists():assert path.read_bytes()==data,f'Refusing changed release file: {path}'
    else:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
def main():
    build=json.loads((HERE/'xbox/build_report.json').read_text())
    inspection=json.loads((HERE/'xbox/image_inspection.json').read_text())
    assert build['build_id']=='FRT3-20260911-A' and build['status']=='linked'
    assert inspection['status']=='passed' and inspection['xbe']==build['xbe']
    assert build['sources_unchanged_during_build']
    for name,digest in build['source_pins'].items():assert sha((HERE/name).read_bytes())==digest,name
    xbe=(HERE/'xbox/bin/default.xbe').read_bytes()
    assert xbe[:4]==b'XBEH' and len(xbe)==build['xbe']['bytes'] and sha(xbe)==build['xbe']['sha256']
    movie=(HERE.parent/'front_end_fidelity/media_work/EQOA.PSS').read_bytes()
    assert len(movie)==96026628 and sha(movie)=='0c79276f2aa9108d5bae2c97d5ddd4ff22c0889a797764287671d320105899ac'
    put(GAME/'default.xbe',xbe);put(GAME/'movies/eqoa.pss',movie)
    readme=f'''EQOA FRONTIERS - ORIGINAL XBOX HARDWARE TEST
Build: {build['build_id']}
XBE SHA256: {sha(xbe)}

Copy the complete EQOA_FRT3 folder to a new Xbox hard-drive folder and launch
its default.xbe. Keep movies/eqoa.pss in the supplied subfolder. Keep the old
FRT2 folder and its run log for comparison. No FTP/deployment was performed.

This candidate addresses the reported lag and crash after I Accept. It uses
faster equivalent UI rendering, a retained audio device with a bounded
hardware-completion handoff, defensive decoder allocation checks, and finer
movie-start/performance logging. Desktop tests pass; the hardware crash fix
and speed improvement still need this Xbox run to be confirmed.

TEST
1. Launch, wait through the legal notice, and scroll the EULA if desired.
2. Press Right to choose I Accept, then A. Default is I Do Not Accept.
3. Let the intro play through to the title on the first run. On a later run,
   A or Start skips it. The first eight decoded pictures are hidden as before.
4. Open Options and check music, controls and saving.
5. Copy EQOA_RUN.TXT from this game folder to the PC before another launch.
   A new launch replaces the log. Preserve it even if the app freezes.

Title: D-pad Left/Right selects, A activates. Start has no title action.
Legal: Start after five seconds shortens the final wait.
EULA: Up/Down scrolls; Left/Right selects; A confirms. B/Start do not dismiss.

The goal remains a 1:1 original-PS2 port with Xbox prompts. This is unfinished:
movie decoder arithmetic, hardware timing/audio/scanout and button artwork
still have documented fidelity limits. Play/network/gameplay are incomplete.
The original title screen stays in place when an unimplemented service is
requested. This candidate does not add invented menus or a fake login.

Local writes: EQOA_RUN.TXT and EQOA_SAVE/game.opt + session.id in the launched
game folder. A new FRT3 folder starts with fresh options. No other title saves
are touched. The graphics/movie come from the user's supplied disc.

SOURCE
{HERE}
The companion EQOA_Frontiers_FRT3_Source.zip is a frontend source snapshot for
the PC. The build still uses the pinned nxdk and preserved recovery workspace.
BUILD_INFO.json records the linked/inspected executable and source hashes.
See LICENSES and the source's local decoder changes for attribution.
'''
    put(GAME/'README.txt',readme.encode())
    info={'build':build,'inspection':inspection,'movie':{'bytes':len(movie),'sha256':sha(movie)},'target_run_observed':False}
    put(GAME/'BUILD_INFO.json',(json.dumps(info,indent=2)+'\n').encode())
    put(GAME/'LICENSES/libmpeg2.txt',(HERE/'movie_source/decoder_vendor/libmpeg2-0.5.1/COPYING').read_bytes())
    put(GAME/'LICENSES/libmpeg2_local_changes.txt',(HERE/'movie_source/decoder_vendor/LOCAL_CHANGES.md').read_bytes())
    put(GAME/'LICENSES/IPU_SPU_GPLv3.txt',(HERE/'movie_source/audio_evidence/COPYING.GPLv3').read_bytes())
    put(GAME/'LICENSES/reference_notes.txt',b'libmpeg2 retains upstream GPL-2.0-or-later notices; two FRT3 failure guards are documented separately.\nIPU/SPU reference adaptations retain GPL-3.0-or-later notices. See source headers for authors.\nOriginal game data is from the supplied disc and is not relicensed by this work.\nSDK dependency revisions are pinned in BUILD_INFO.json.\n')
    files=[{'path':p.relative_to(GAME).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(GAME.rglob('*')) if p.is_file()]
    put(GAME/'SHA256SUMS.txt',''.join(f"{r['sha256']}  {r['path']}\n" for r in files).encode())
    sources=set()
    allowed={'.cpp','.hpp','.c','.h','.py','.sh','.md','.json','.tsv','.csv','.ac','.am','.in'}
    for directory in ('native','assets','xbox','movie_source','startup_source','startup_assets','controller_source','gs_source','audio_source','storage_source','transition_source','tests','performance'):
        for p in (HERE/directory).rglob('*'):
            if not p.is_file():continue
            if any(part in ('objects','host','host_test','decoder_target','target','review_work','__pycache__') or part.endswith('_host') for part in p.relative_to(HERE).parts):continue
            if p.suffix.lower() in allowed or p.name in ('COPYING','AUTHORS','README','COPYING.GPLv3','COPYING.GPL-3.0'):sources.add(p)
    for name in ('README.md','HARDWARE_FIX.md','HANDOFF_CURRENT.md','test_runtime.py','runtime_test.cpp','package_hardware_test.py','checkpoint_candidate.py'):sources.add(HERE/name)
    for name in ('AUDIO_LIFECYCLE_REVIEW.md','audio_lifecycle_review.json','audit_audio_lifecycle.py'):sources.add(HERE/'review_work'/name)
    sources.update((HERE.parent/'front_end_fidelity/native').glob('title_*.hpp'))
    sources.update((HERE.parent/'front_end_fidelity/native').glob('title_*.cpp'))
    sources.add(HERE.parent/'frontend_runtime/assets/assets.hpp')
    archives=[]
    for path,entries in ((OUTPUT/'EQOA_Frontiers_FRT3_Source.zip',[(p,p.relative_to(ROOT).as_posix()) for p in sorted(sources)]),
                         (OUTPUT/'EQOA_Frontiers_FRT3.zip',[(p,p.relative_to(RELEASE).as_posix()) for p in sorted(GAME.rglob('*')) if p.is_file()])):
        assert not path.exists(),f'Refusing to replace {path}'
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p,name in entries:z.write(p,name)
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            for p,name in entries:assert sha(z.read(name))==sha(p.read_bytes()),name
        archives.append({'path':str(path),'bytes':path.stat().st_size,'sha256':sha(path.read_bytes())})
    report={'build_id':build['build_id'],'game_directory':str(GAME),'files':files,'source_snapshot_files':len(sources),'source_archive':archives[0],'archive':archives[1],'all_archived_files_verified':True,'target_deployed':False,'target_executed':False}
    (HERE/'hardware_package.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2))
if __name__=='__main__':main()
