"""Package a verified local hardware candidate without deploying or overwriting saves."""
from pathlib import Path
import hashlib,json,zipfile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
WORKSPACE=ROOT.parent
OUTPUT=WORKSPACE/'output'
RELEASE=OUTPUT/'EQOA_Frontiers_FRT2'
GAME=RELEASE/'EQOA_FRT2'
def digest(data):return hashlib.sha256(data).hexdigest()
def put(path,data):
    assert path.resolve().is_relative_to(RELEASE.resolve())
    if path.exists():assert path.read_bytes()==data,f'Refusing different existing release file: {path}'
    else:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
def main():
    build=json.loads((HERE/'xbox/build_report.json').read_text())
    inspection=json.loads((HERE/'xbox/image_inspection.json').read_text())
    assert build['status']=='linked' and build['sources_unchanged_during_build']
    for name,sha in build['source_pins'].items():assert digest((HERE/name).read_bytes())==sha,name
    xbe=(HERE/'xbox/bin/default.xbe').read_bytes()
    assert len(xbe)==build['xbe']['bytes'] and digest(xbe)==build['xbe']['sha256']
    assert xbe[:4]==b'XBEH'
    movie=(HERE.parent/'front_end_fidelity/media_work/EQOA.PSS').read_bytes()
    assert len(movie)==96026628 and digest(movie)=='0c79276f2aa9108d5bae2c97d5ddd4ff22c0889a797764287671d320105899ac'
    put(GAME/'default.xbe',xbe);put(GAME/'movies/eqoa.pss',movie)
    readme=f'''EQOA FRONTIERS - ORIGINAL XBOX HARDWARE CANDIDATE
Build: {build['build_id']}
XBE SHA256: {digest(xbe)}

Copy the complete EQOA_FRT2 folder to a new folder on your Xbox hard drive,
then launch its default.xbe. Keep movies/eqoa.pss beside it in the supplied
movies directory. Do not mix this with an older XBE or overwrite another
title's folder. The original movie and graphics come from your supplied disc.

This build adds the original controller check/notice, legal notice, EULA,
opening movie, title music/fade, original Options screens and local saving.
The target remains a 1:1 original-PS2 port with Xbox button prompts. This is
an unfinished hardware test candidate, not a claim of full 1:1 completion.
Movie decoder pixel arithmetic, target cadence, audio latency and performance
still need validation. Play/network login/gameplay and battle-music previews
are not connected. The main title selection remains at the original screen
when an unimplemented service is requested; no successful login is fabricated.

CONTROLS
Legal: wait, or press Start after five seconds to shorten the final wait.
EULA: D-pad Up/Down scroll; Right chooses I Accept; A confirms. Default is
I Do Not Accept. Its notice is closed with A. B/Start do not dismiss it.
Movie: let the complete intro play for the first timing test. A or Start
skips it on a later run. The first eight decoded pictures are hidden.
Title: D-pad Left/Right selects; A activates. Start has no title action.
Options: original pages/confirmation controls, with Xbox A/B prompts.

HARDWARE CHECK
1. Verify legal notice, EULA scrolling/acceptance, movie and title appear.
2. Listen for movie/title sound, and note stutter, freezes or sound dropouts.
3. Open Options, change a setting, save, relaunch and check persistence.
4. Copy EQOA_RUN.TXT back from the same Xbox game folder after testing.
   It records the build, startup route, movie/UI timings and actual failures.
   A short video or screenshots of any failure are useful with the log.
   The log is replaced on each launch; preserve it before another run.

The app creates only EQOA_RUN.TXT and EQOA_SAVE/game.opt + session.id in its
own launched game folder. A read-only launch cannot save/log. No console
deployment or execution was performed by the packaging script.

SOURCE AND EVIDENCE
Working project: {HERE}
Companion EQOA_Frontiers_FRT2_Source.zip is a frontend source snapshot for
the PC. Building still uses the pinned nxdk and preserved recovery workspace.
BUILD_INFO.json records the exact source/object/dependency/build inspection.
GPL/reference notices are in LICENSES. Keep the source snapshot on the PC;
only EQOA_FRT2 needs to be copied to the Xbox.
'''
    put(GAME/'README.txt',readme.encode('utf-8'))
    info={'build':build,'inspection':inspection,'movie':{'bytes':len(movie),'sha256':digest(movie)},'target_run_observed':False}
    put(GAME/'BUILD_INFO.json',(json.dumps(info,indent=2)+'\n').encode())
    put(GAME/'LICENSES/libmpeg2.txt',(HERE/'movie_source/decoder_vendor/libmpeg2-0.5.1/COPYING').read_bytes())
    put(GAME/'LICENSES/IPU_SPU_GPLv3.txt',(HERE/'movie_source/audio_evidence/COPYING.GPLv3').read_bytes())
    put(GAME/'LICENSES/reference_notes.txt',b'libmpeg2 0.5.1 retains its upstream GPL-2.0-or-later notices.\nIPU/SPU reference adaptations retain GPL-3.0-or-later notices.\nSee source headers and the companion source snapshot for authors/provenance.\nOriginal game data is from the supplied disc and is not relicensed by this work.\nThe source-built Xbox SDK dependency is pinned in BUILD_INFO.json.\n')
    files=[]
    for p in sorted(GAME.rglob('*')):
        if p.is_file():files.append({'path':p.relative_to(GAME).as_posix(),'bytes':p.stat().st_size,'sha256':digest(p.read_bytes())})
    put(GAME/'SHA256SUMS.txt',''.join(f"{r['sha256']}  {r['path']}\n" for r in files).encode())
    # Source snapshot: authored code, upstream decoder, evidence documents and
    # the immutable source files borrowed directly by this runtime. It excludes
    # local executables, media dumps, project databases and host output folders.
    allowed={'.cpp','.hpp','.c','.h','.py','.sh','.md','.json','.tsv','.csv','.ac','.am','.in'}
    sources=set()
    for name in ('native','assets','xbox','movie_source','startup_source','startup_assets','controller_source','gs_source','audio_source','storage_source','transition_source','tests'):
        for p in (HERE/name).rglob('*'):
            if not p.is_file():continue
            if any(part in ('objects','host','decoder_host','decoder_target','playback_host','run_log_host','movie_player_host','fake_audio','fake_storage','fake_video') or part.endswith('_host') for part in p.relative_to(HERE).parts):continue
            if p.suffix.lower() in allowed or p.name in ('COPYING','AUTHORS','README','COPYING.GPLv3','COPYING.GPL-3.0'):sources.add(p)
    for name in ('README.md','test_runtime.py','runtime_test.cpp','package_hardware_test.py'):sources.add(HERE/name)
    sources.update((HERE.parent/'front_end_fidelity/native').glob('title_*.hpp'))
    sources.update((HERE.parent/'front_end_fidelity/native').glob('title_*.cpp'))
    sources.add(HERE.parent/'frontend_runtime/assets/assets.hpp')
    source_zip=OUTPUT/'EQOA_Frontiers_FRT2_Source.zip'
    assert not source_zip.exists(),'Refusing to replace existing source snapshot'
    with zipfile.ZipFile(source_zip,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(sources):z.write(p,p.relative_to(ROOT).as_posix())
    zip_path=OUTPUT/'EQOA_Frontiers_FRT2.zip'
    assert not zip_path.exists(),'Refusing to replace existing release archive'
    with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(GAME.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(RELEASE).as_posix())
    with zipfile.ZipFile(zip_path) as z:
        assert z.testzip() is None
        for r in files:assert digest(z.read('EQOA_FRT2/'+r['path']))==r['sha256']
    with zipfile.ZipFile(source_zip) as z:assert z.testzip() is None
    report={'build_id':build['build_id'],'game_directory':str(GAME),'files':files,'source_snapshot_files':len(sources),
            'archive':{'path':str(zip_path),'bytes':zip_path.stat().st_size,'sha256':digest(zip_path.read_bytes())},
            'source_archive':{'path':str(source_zip),'bytes':source_zip.stat().st_size,'sha256':digest(source_zip.read_bytes())},
            'source_pins_match_inspected_build':True,'all_archived_files_verified':True,'target_deployed':False,'target_executed':False}
    (HERE/'hardware_package.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2))
if __name__=='__main__':main()
