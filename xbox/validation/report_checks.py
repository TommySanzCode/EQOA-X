"""Shared package integrity, isolated playthrough and unedited capture checks."""
import json
import shutil
from pathlib import Path
from PIL import Image
from report_graphics import LAB, COLD, BUILDS, read, complete, motion, check, digest, xbox_image


def moving(prefix, play):
    case = motion(play, prefix)
    items = []
    for i in range(12):
        route = read(play / (prefix + '-%02d.json' % i))
        for p in route['passes']:
            s = p['frame_stats']
            check(p['travel'] > .5 and p['turn'] > .15 and
                  all(v['ok'] and not v['errors'] and v['world'] == route['point']['world']
                      for v in p['views']), 'Walk or turn missing')
            items.append(dict(read_ms=s['read_ms'], wait_ms=s['gpu_ms'], distance=p['travel'],
                              actor_median_ms=p['median']['actors'], world_median_ms=p['median']['world']))
    for r, detail in zip(case['passes'], items):
        r.update(detail)
    return case


def crossing(name, play):
    r = read(play / (name + '.json'))
    check(r['capture'] == play.name and len(r['crossings']) == 4, 'Missing crossing')
    out = []
    for i, c in enumerate(r['crossings']):
        z, stats = c['zones'], c['frame_stats']
        check((z[0], z[-1]) == ((13, 9) if not i % 2 else (9, 13)) and
              sum(a != b for a, b in zip(z,z[1:])) == 1 and c['distance'] > 0 and
              len(z) == len(c['views']) and all(x['world'] == 1 and x['ok'] and not x['errors']
                  for x in c['views']) and stats['frames'] and not (stats['errors'] or stats['missing']),
              'Missing uninterrupted walk across seam')
        out.append(dict(start=z[0], end=z[-1], fps=c['fps'], travel=c['distance'],
                        frames=stats['frames'], errors=stats['errors'], worst_ms=stats['worst'],
                        p99_ms=stats['p99'], stalls=stats['stalls'], read_ms=stats['read_ms'],
                        low_kib=stats['free_kib']))
    return out



def release(version, host, client, cold_start, recorder, replays):
    build = BUILDS / ('Build-' + version)
    exe = build / 'EQOA/client.xbe'
    iso = build / f'EQOA-Frontiers-{version}.iso'
    sums = {k:v for v,k in (line.split('  ') for line in (build/'SHA256SUMS.txt').read_text().splitlines())}
    if version=='06g' and not iso.exists():
        import boot_layer
        record,files=boot_layer.validate('launch'+version)
        xbe,disc=digest(exe),record['disc']
        check(sums=={'EQOA/client.xbe':xbe} and record['xbe']==xbe,'Unverified client patch')
    else:
        xbe, disc = digest(exe), digest(iso)
        check(sums == {'EQOA/client.xbe':xbe, iso.name:disc}, 'Bad package checksums')
        files = xbox_image(iso)
    base = xbox_image(BUILDS / 'Build-05/EQOA-Frontiers.iso')
    check(len(files) == 178 and files.keys() == base.keys() and files['client.xbe'] == xbe and
          [k for k in files if files[k] != base[k]] == ['client.xbe'], 'Unexpected image difference')
    local = read(host / f'fix{version}-pack.json')
    complete(client, local['disc'])
    if 'layer' in local:
        import session_layer
        check(session_layer.verify(host,'fix'+version)==local and local['xbe']==xbe and
              digest(host/('fix'+version+'.qcow2'))==local['disc'],'Different private client')
        a=xbox_image(host/local['layer']['backing'])
        a['default.xbe']=local['xbe']
    else:
        check(xbe == local['xbe'] and digest(host / f'fix{version}.iso') == local['disc'],
              'Packaged client was not exercised')
        a = xbox_image(host / f'fix{version}.iso')
    check(a['default.xbe'] == xbe and
          {k:v for k,v in a.items() if k.startswith('data/')} ==
          {k:v for k,v in files.items() if k.startswith('data/')}, 'Different live-test game data')
    lines = [json.loads(q) for q in (client/'startup.jsonl').read_text().splitlines()]
    scenes_seen = [r.get('scene', -1) for r in lines]
    entries = sum(k == 5 and prev != 5 for prev, k in zip([-1] + scenes_seen, scenes_seen))
    check(entries >= 2, 'No world re-entry')
    play = read(client / f'report{version}.json')
    check(play['revision'] == version and play['errors'] == 0 and play['intervals'] == 1024 and
          play['fps'] == round(1000*play['intervals']/play['elapsed_ms'], 1), 'Gameplay report')
    complete(cold_start, disc)
    boot = [json.loads(q) for q in (cold_start / 'startup.jsonl').read_text().splitlines()]
    phases = list(dict.fromkeys(r['phase'] for r in boot))
    check('agreement' in phases and 'legal' in phases and
          not any(r.get('missing') or r.get('unsupported') for r in boot), 'Cold start failed')
    import numpy as np
    # The recorder writes raw signed PCM after a fixed 44-byte wave header.
    audio = np.fromfile(cold_start / 'output.wav', dtype='<i2', offset=44).reshape(-1,2)
    nonzero = np.count_nonzero(audio,axis=0).tolist()
    peaks = np.max(np.abs(audio.astype(int)),axis=0).tolist()
    check(min(nonzero) > 0 and max(peaks) < 32767, 'Silent or clipped menu audio')
    live = read(host / recorder / 'recording.json')
    check(live['music'] and all(files['data/'+k.lower()]==v for k,v in live['media']['files'].items()),
          'Unexpected field media')
    for tag in replays:
        name = Path(read(COLD/tag/'status.json')['disc']).stem
        meta = read(LAB/name/'build.json')
        check(meta['media']['files'] == live['media']['files'], 'Media drift at '+tag)
    return dict(client_sha256=xbe, disc_sha256=disc, files=len(files), changed=['client.xbe'],
                local_session=client.name, world_entries=entries, field_report=play,
                cold_start=cold_start.name, phases=phases, nonzero_samples=nonzero, peaks=peaks)


def gallery(photos, out, client, names, comparison, views=(4, 10, 12)):
    images = {name: client / path for name, path in names.items()}
    for index in views:
        images['view%d'%index] = COLD / comparison / photos['views'][index]['image']
    index = {}
    for name, source in images.items():
        with Image.open(source) as pic:
            check(pic.size == (640,480) and pic.format == 'PNG', 'Unexpected capture')
            pic.verify()
        sha = digest(source)
        path = out / (name+'.png')
        if not path.exists():
            shutil.copyfile(source, path)
        check(digest(path) == sha, 'Different gallery image')
        index[name] = dict(file=path.name, sha256=sha, capture=source.parent.name, original=source.name)
    return index
