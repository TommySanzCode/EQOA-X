"""Build a C11 archive and run a client diagnostic on all CHAR.ESF playlists."""
import csv
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from client_actions_index import characters, RUNTIME
from disc import ROOT, digest

BIN = ROOT/'analysis/bin'


def records():
    # Give the C program unresolved playlist slots. Unlike the EE test fixture
    # that uses slot numbers, each stand-in handle here is an archive offset.
    for c in characters():
        if len(c.triggers)>6:
            raise ValueError('Unsupported trigger count')
        yield struct.pack('<Iiii6I',c.offset,c.race,c.skeleton,len(c.triggers),
                          *c.triggers,*([0]*(6-len(c.triggers))))
        for slot,plain in enumerate(RUNTIME.iter_unpack(c.initial())):
            entry = list(plain)
            if slot in c.stored:
                row = c.stored[slot]
                for index,source,ids in [(0,0,c.clips),(1,1,c.clips),(6,5,c.sounds),(7,8,c.sounds)]:
                    entry[index] = ids[row[source]] if row[source] else -1
            yield RUNTIME.pack(*entry)


def read(path):
    with path.open(encoding='utf8',newline='') as stream:
        return list(csv.DictReader(stream,delimiter='\t'))


def verify(trace):
    actions = {(r['sprite'],r['slot']):r for r in read(ROOT/'analysis/character_actions.tsv')}
    triggers = {r['sprite']:r for r in read(ROOT/'analysis/character_triggers.tsv')}
    seen = set()
    for r in read(trace):
        sprite,slot,attachment = r['sprite'],r['slot'],r['attachment']
        if (sprite,attachment) in seen or slot!={'0':'35','1':'32'}[attachment]:
            raise ValueError('Unexpected action selection')
        seen.add((sprite,attachment))
        action = actions[sprite,slot]
        if (r['clip'],r['sound']) != (action['anim0'] or '-1',action['sound0'] or '-1'):
            raise ValueError('Resource offset mismatch')
        if any(r[k]!=triggers[sprite][k] for k in ('fx1','fx2','fx3','fx4')):
            raise ValueError('Trigger mismatch')
    if len(seen)!=1136:
        raise ValueError('Incomplete host trace')
    return len(seen)


def main():
    if sys.byteorder!='little':
        raise ValueError('Expected a little-endian host')
    cc = os.environ.get('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
    sibling = Path(cc).with_name('llvm-ar.exe')
    ar = os.environ.get('AR') or (str(sibling) if sibling.is_file() else shutil.which('ar'))
    if not ar:
        raise ValueError('Set AR to an ar-compatible program')
    BIN.mkdir(parents=True,exist_ok=True)
    args = [cc,'-std=c11','-O2','-ffp-contract=off','-Wall','-Wextra','-Werror','-pedantic','-Iinclude']
    objs = []
    for source in sorted((ROOT/'src').glob('eqoa_*.c')):
        obj = BIN/(source.stem+'.o')
        subprocess.run([*args,'-c',source,'-o',obj],cwd=ROOT,check=True)
        objs.append(obj)
    library = BIN/'libfrontiers.a'
    subprocess.run([ar,'rcs',library,*objs],cwd=ROOT,check=True)
    exe = BIN/('frontiers_probe.exe' if os.name=='nt' else 'frontiers_probe')
    subprocess.run([*args,'tools/probe.c',library,'-o',exe],cwd=ROOT,check=True)
    fixture = BIN/'characters.bin'
    fixture.write_bytes(b''.join(records()))
    trace = ROOT/'analysis/host_trace.tsv'
    output = subprocess.check_output([exe,fixture],cwd=ROOT)
    if trace.is_file():
        if trace.read_bytes() != output:
            raise ValueError('The diagnostic diverged from the preserved baseline')
    else:
        with trace.open('xb') as out:
            out.write(output)
    result = dict(trace_rows_verified=verify(trace),compiler=subprocess.check_output(
        [cc,'--version'],text=True).splitlines()[0],objects=[o.name for o in objs],
        hashes={f.name:digest(f) for f in [fixture,library,exe,trace]},
        scope='New C diagnostic. Scripted frames, type 8 on two attachments, injected playback success.')
    (ROOT/'analysis/host.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(result)


if __name__=='__main__':
    main()
