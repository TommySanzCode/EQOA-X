"""Recover the original ESF bias for every Xbox geometry surface.

Use the existing compiler in a private temporary Rust project. Only the
diagnostic copy gets an extra output stream. Require equality of the entire
released geometry and texture files before saving per-pass bias values.
No change to the client, PC host, user data or original disc.
"""
import argparse
from collections import Counter
import json
import mmap
import os
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

from material_lod import BUILD05, ROOT, mesh_rows, sources, emit_counts, require
from verify_release import digest

LAB = Path(__file__).resolve().parent / 'runs/boot-focus'
HOST = ROOT / 'xbox/host'
CRATES = ROOT / 'xbox/references/eqoa-rust-client-vanilla/crates'
STEMS = ['actors', 'sky'] + ['w'+str(n) for n in range(7)]


def instrument(project):
    # Reuse the compiler without touching its regular output directories.
    src = project / 'src'
    (src / 'bin').mkdir(parents=True)
    for name in ('scenery', 'special', 'sky', 'spells', 'trims', 'dress', 'worn'):
        shutil.copyfile(HOST / 'src' / (name + '.rs'), src / (name + '.rs'))
    for name in ('actors', 'disc'):
        data = (HOST / 'src/bin' / (name + '.rs')).read_text(encoding='utf-8')
        data = data.replace('../../../references/eqoa-rust-client-vanilla/crates/', CRATES.as_posix()+'/')
        (src/'bin'/(name + '.rs')).write_text(data, encoding='utf-8')
    code = (HOST/'src/worlds.rs').read_text(encoding='utf-8')
    changes = [
        ('pub geo:Output,', 'pub geo:Output, bias:Output,'),
        ('Ok(Self{lib,share_vertices:', 'Ok(Self{lib,bias:file(dir,&format!("{stem}.lod"))?,share_vertices:'),
        ('let l=batch.layers.get(layer_no);', '''let l=batch.layers.get(layer_no);
                let raw=l.map(|v|v.lod_bias.to_bits()).unwrap_or(u32::MAX);
                self.bias.write_all(&raw.to_le_bytes())?;''')]
    for old, new in changes:
        require(code.count(old) == 1, 'Review change to the compiler')
        code = code.replace(old, new)
    (src/'worlds.rs').write_text(code, encoding='utf-8')
    manifest = '''[package]
name = "frontiers-lod-measurement"
version = "0.1.0"
edition = "2024"
publish = false

[dependencies]
'''
    for dep in ('esf', 'vi'):
        manifest += dep+' = { path = '+json.dumps((CRATES/dep).as_posix())+' }\n'
    (project/'Cargo.toml').write_text(manifest, encoding='utf-8')
    # Cargo drops unrelated host dependencies when resolving offline.
    shutil.copyfile(HOST/'Cargo.lock', project/'Cargo.lock')
    return {s.name: digest(s) for s in sorted(src.rglob('*.rs'))}


def compile_data(project):
    env = dict(os.environ, RUSTUP_HOME=str(HOST/'local/rustup'),
               PATH='C:/msys64/mingw64/bin;'+os.environ['PATH'],
               CARGO_TARGET_DIR=str(project/'target'))
    cmd = ['cargo', '+stable-x86_64-pc-windows-gnu', 'build', '--offline', '--release', '--bins']
    subprocess.run(cmd, cwd=project, env=env, check=True, timeout=600)
    for name in ('disc', 'actors'):
        exe = project/'target/release'/(name+'.exe')
        subprocess.run([exe, ROOT/'extracted'], cwd=project, env=env, check=True, timeout=600)
    return project/'xbox/dist/EQOA/data'


def validate(data, directory):
    src, _, _ = sources()
    checks, bins, mips, ambiguities = {}, Counter(), Counter(), Counter()
    values = {}
    for stem in STEMS:
        for ext in ('.geo', '.tex'):
            file = stem + ext
            checks[file] = digest(data/file)
            require(checks[file] == digest(directory/file), 'Compiler differs at ' + file)
        codes = (data/(stem+'.lod')).read_bytes()
        values[stem] = codes
        i = 0
        with (directory/(stem+'.geo')).open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as geo:
            for at, layer, p, key, count, off, size, depth in mesh_rows(geo):
                value, = struct.unpack_from('<f', codes, 4*i)
                i += 1
                if not count or not size:
                    continue
                options = src.get(key, set())
                require(value in options, (stem, at, layer, value, 'Unmatched original layer'))
                if len(options) > 1:
                    ambiguities[value] += 1
                if depth > 1:
                    mips[value] += 1
                bins[value] += 1
        require(4*i == len(codes), 'Layer count in ' + stem)
        checks[stem+'.lod'] = digest(data/(stem+'.lod'))
        print(stem, i, 'layers matched against full geometry and textures', flush=True)
    require(sum(bins.values()) == 457550 and sum(ambiguities.values()) == 94459, 'Unexpected totals')
    return values, dict(checked=checks, counts=emit_counts(bins), mip=emit_counts(mips),
                        resolved=emit_counts(ambiguities))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination', type=Path)
    args = p.parse_args()
    out = args.destination.resolve()
    require(out.parent == LAB and not out.exists(), 'Choose a fresh name in the boot lab')
    with TemporaryDirectory(dir=LAB, prefix='lod-export-') as temp:
        project = Path(temp)
        hashes = instrument(project)
        data = compile_data(project)
        values, info = validate(data, BUILD05)
        info['compiler'] = hashes
        info['rust_lock'] = digest(project/'Cargo.lock')
        out.mkdir()
        for stem, encoded in values.items():
            with (out/(stem+'.lod')).open('xb') as f:
                f.write(encoded)
        with (out/'receipt.json').open('x') as f:
            json.dump(info, f, indent=2)
            f.write('\n')
        print(info['counts'], 'resolved overlaps', info['resolved'])


if __name__ == '__main__':
    main()
