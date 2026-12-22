"""Maintainer-only build of the pinned readers, libraries and guide tables."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

def prepare(source, kit, cache=None, offline=False):
    kit.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(source / 'xbox'))
    import from_iso
    env=from_iso.tools(offline)
    # Keep personal user and Cargo cache paths out of release diagnostics.
    env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(
        "--remap-path-prefix="+str(path)+"="+alias
        for path,alias in ((Path.home(), "home"),(kit, "kit")))
    for f in from_iso.inputs(source):
        target=kit/f
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source/f, target)
    cmd=[sys.executable,'-B','-u',Path(__file__).resolve(),'--staged',kit]
    if cache:
        cmd.extend(['--cache',cache])
    if offline:
        cmd.append('--offline')
    subprocess.run(cmd, cwd=kit,env=env,check=True)


def staged(kit, cache=None, offline=False):
    sys.path.insert(0, str(kit / 'xbox'))
    import iso_inputs, iso_sdk
    iso_inputs.prepare(offline,cache)
    with ThreadPoolExecutor(max_workers=1) as pool:
        sdk=pool.submit(iso_sdk.install,kit,offline=offline,cache_root=cache)
        iso_inputs.cargo(offline)
        subprocess.run(['rustc','--edition=2024','-O','xbox/validation/masks14i.rs',
                        '-o','xbox/host/target/release/cloth_masks.exe'],check=True)
        # The only character creation input to starter_routes is the ten class masks.
        # Keep the scratch header outside the shipped files. The runtime compares
        # the mask list with the retail choices on each player's own disc.
        from offline import CLASS_MASKS
        ui=kit/'xbox/content/ui_data.hpp'
        ui.parent.mkdir(exist_ok=True)
        ui.write_text('constexpr Race races[]={\n'+''.join(
            '{0,{0},{0},%d,0.0f,0.0f},\n' % mask for mask in CLASS_MASKS)+'};\n',encoding='ascii')
        iso_inputs.tables()
        sdk.result()
    print('Offline toolchain built.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parents[2])
    parser.add_argument('--cache',type=Path)
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--staged',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('kit',type=Path)
    a=parser.parse_args()
    cache=a.cache.resolve() if a.cache else None
    if a.staged:
        staged(a.kit.resolve(), cache, a.offline)
    else:
        prepare(a.source.resolve(),a.kit.resolve(),cache,a.offline)
