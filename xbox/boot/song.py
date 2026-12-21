"""Use one source definition for the pointer-free Xbox music handoff."""
import re
import shutil

def extend(header):
    src=header.read_bytes()
    anchor=b'class Mixer {'
    if src.count(anchor)!=1:raise ValueError('Review UI mixer')
    header.write_bytes(src.replace(anchor,anchor+b'\n    friend struct SongBridge;'))


def stage_sources(work,native):
    # Preserve relative includes for every C++ unit. This keeps the augmented
    # mixer declaration identical across both programs, with no SDK edits.
    dst=work/'tree'
    front=native/'frontend_iteration9b'
    app=front/'xbox'
    seen=set()
    def copy(src):
        src=src.resolve()
        if src in seen or not src.is_relative_to(native) or not src.is_file():return
        seen.add(src)
        target=dst/src.relative_to(native)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,target)
        for name in re.findall(rb'(?m)^\s*#\s*include\s+"([^"\r\n]+)"',src.read_bytes()):
            copy(src.parent/name.decode())
    for line in (app/'translation_units.tsv').read_text().splitlines():
        name,src=line.split('\t')
        if src.endswith('.cpp') or name=='pbkit_local':copy(app/src)
    copy(front/'native/renderer.hpp')
    alt=dst/'frontend_iteration9b'
    extend(alt/'native/ui_audio.hpp')
    for file in ('build.sh','translation_units.tsv'):shutil.copyfile(app/file,alt/'xbox'/file)
    # Keep a manifest for every source pulled through a quoted include.
    (work/'source-dependencies.txt').write_text(''.join(p.relative_to(native).as_posix()+'\n' for p in sorted(seen)))
    return alt
