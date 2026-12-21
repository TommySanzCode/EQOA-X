"""Package the 08c hardware candidate and reviewed frames. No runtime certification."""
from zipfile import ZipFile, ZIP_DEFLATED
from preview_patch import (HERE, read, check, digest, frame, complete,
                           check_character_capture, desktop_frames)
from stage_gameplay import BASE08A_LAUNCHER

def main():
    plan = read(HERE / 'preview08c.json')
    d = HERE.parent / 'dist/playtests/Build-08c'
    files = ['EQOA/default.xbe', 'EQOA/client.xbe', 'START-HERE.txt', 'SHA256SUMS.txt']
    iso = 'EQOA-Frontiers-08c.iso'
    sums = {n: h for h,n in (line.split('  ') for line in (d / files[-1]).read_text().splitlines())}
    check(set(sums) == set(files[:2] + [iso]), 'Unexpected manifest')
    check(sums[files[0]] == BASE08A_LAUNCHER, 'Unexpected launcher')
    for name, h in sums.items():
        check(digest(d / name) == h, name)
    complete(HERE / 'runs/boot-focus/package08c' / plan['boot'], sums[iso])
    lab = HERE / 'runs' / plan['lab']
    layer = read(lab / 'fix08c-pack.json')
    source = lab / 'pad04' / plan['live']
    status = read(source / 'status.json')
    check(status['sha256'] == layer['disc'] and layer['xbe'] == sums[files[1]], 'Source build differs')
    check(status['status'] == 'closed' and status['stock_ram'] == 64, 'Expected stopped 64 MB guest')
    print('Capture exit', status['returncode'], status.get('audio_error'), '- runtime certification pending')
    check('Experimental preview' in (d / files[2]).read_text(), 'Missing preview notice')
    report = read(source / 'report08c.json')
    check((report['revision'],report['intervals'],report['errors']) == ('08c',1024,0), 'Session report')
    gallery = d / 'Screenshots'
    gallery.mkdir(exist_ok=True)
    for key, raw in plan['screens'].items():
        check(key.isalnum() and raw.endswith('.png') and raw[:-4].isdigit(), 'Unexpected path')
        check_character_capture(source / raw)
        frame(source / raw, gallery / (key+'.png'), True)
    count = len(plan['screens']) + desktop_frames(plan, gallery, True, 'character')
    patch = d / 'EQOA-Frontiers-08c-patch.zip'
    if not patch.exists():
        with ZipFile(patch, 'x', compression=ZIP_DEFLATED) as z:
            for name in files:
                z.write(d / name, name)
    with ZipFile(patch) as z:
        check(z.namelist() == files and z.testzip() is None, 'Unexpected archive')
        for name in files:
            check(z.read(name) == (d / name).read_bytes(), name)
    print(count, 'frames', patch.stat().st_size, digest(patch))

if __name__ == '__main__':
    main()
