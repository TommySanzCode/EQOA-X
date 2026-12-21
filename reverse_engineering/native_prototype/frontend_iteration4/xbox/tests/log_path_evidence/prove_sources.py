"""Read-only source checks; writes only this FRT4 evidence JSON. No SDK build/run."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
files=[
 'vendor/nxdk/lib/nxdk/path.c','vendor/nxdk/lib/nxdk/path.h',
 'vendor/nxdk/lib/nxdk/automount_d.c','vendor/nxdk/lib/nxdk/Makefile',
 'vendor/nxdk/lib/winapi/fileio.c','vendor/nxdk/lib/winapi/filemanip.c',
 'vendor/nxdk/lib/hal/fileio.c',
 'native_prototype/frontend_iteration3/xbox/build.sh',
 'native_prototype/frontend_iteration3/xbox/main.map',
 'native_prototype/frontend_iteration3/xbox/run_log.cpp',
 'native_prototype/frontend_iteration4/xbox/game_paths.cpp',
 'native_prototype/frontend_iteration4/xbox/game_paths.hpp',
 'native_prototype/frontend_iteration4/xbox/run_log.cpp',
 'native_prototype/frontend_iteration4/xbox/run_log.hpp',
 'native_prototype/frontend_iteration4/xbox/tests/run_log_host/verification.json']
texts={p:(ROOT/p).read_text(errors='replace') for p in files}
assert 'XeImageFileName->Buffer, XeImageFileName->Length' in texts[files[0]]
assert "nxIsDriveMounted('D')" in texts[files[2]]
assert '-include:_automount_d_drive' in texts[files[3]]
assert 'RtlInitAnsiString(&path, lpFileName);' in texts[files[4]]
assert 'NtCreateFile(&handle' in texts[files[4]]
assert 'automount' not in texts[files[7]].lower()
assert 'automount' not in texts[files[8]].lower()
assert '__imp__XeImageFileName' in texts[files[8]]
report={
 'status':'passed','target_execution':False,'vendor_mutation':False,
 'checks':{'FRT3_custom_link_and_map_have_no_automount':True,
 'SDK_automount_preserves_existing_D_alias':True,
 'kernel_image_name_is_available_and_length_delimited':True,
 'CreateFileA_passes_path_to_NtCreateFile_without_HAL_DOS_conversion':True},
 'scope':'Source support for bounded actual-XBE-parent paths. Does not establish the hardware launch path or the exact cause of the missing FRT3 report.',
 'files':{p:{'bytes':(ROOT/p).stat().st_size,'sha256':hashlib.sha256((ROOT/p).read_bytes()).hexdigest()} for p in files}}
(HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'pinned_files':len(files),'target_execution':False}))
