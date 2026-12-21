"""Compare frame-stage totals in timing-only 64 MiB replays. Does not read guest buffers."""
import json
from pathlib import Path
from statistics import median
import argparse

HERE=Path(__file__).resolve().parent
COLD=HERE/'runs/boot-focus/cold'
def report(path,require_complete=True):
    shots=json.loads((path/'timing.json').read_text())
    state=path/'status.json'
    if not require_complete and not state.exists():state=path.parent/'status.json'
    status=json.loads(state.read_text())
    if status['capture']!=path.name:raise ValueError('Wrong session')
    if require_complete:
        if status['status']!='closed' or status['returncode'] or status['stock_ram']!=64:
            raise ValueError('Emulator receipt missing')
        if len(shots['views'])!=len(shots['samples']):raise ValueError('Not all views timed')
    meta=json.loads((COLD.parent/shots['name']/'build.json').read_text())
    if not meta['schedule'] or meta['deferred_readback'] or meta['disc']!=status['sha256'] or shots['disc']!=meta['disc']:
        raise ValueError('Timing image mismatch')
    raw=(path/'startup.jsonl').read_text().splitlines()
    lines=[json.loads(line) for line in raw if line.endswith('}')]
    rows=[]
    for i,scene in enumerate(shots['views']):
        times=[v for v in lines if v.get('scene')==20+i and scene['first']<=v['seconds']<=scene['last'] and 'pacing' in v]
        if len(times)<10:raise ValueError('Missing stage sample')
        a,b=times[0],times[-1]
        delta={k:(b['pacing'][k]-a['pacing'][k])&0xffffffff for k in a['pacing']}
        n=delta.pop('frames')
        if not n or abs(n-scene['presented'])>2:raise ValueError('Mismatched frame counter')
        avg={k:round(v/n,3) for k,v in delta.items()}
        screen={k:b['flip'][k]-a['flip'][k] for k in ('busy_start','busy_end','guarded','requeued','in_world')}
        if any(screen[k] for k in ('busy_start','busy_end','in_world')):raise ValueError('Draw on visible surface')
        rows.append(dict(index=i,frames=n,fps=scene['fps'],interval=round(1000/scene['fps'],3),
                         per_frame=avg,surface_checks=screen))
    return dict(capture=path.name,name=shots['name'],views=rows,samples=shots['samples'])

def display(data):
    fields='vbl jump acquire clear cachedlight cachedsubmit actors overlay finish vbl_calls'.split()
    print(data['name'],data['capture'],'/ fps, frame ms,',' '.join(fields))
    for r in data['views']:
        print(r['index'],round(r['fps'],2),round(r['interval'],1),*[round(r['per_frame'][k],2) for k in fields])
    print('Median FPS',median(r['fps'] for r in data['views']))
    print({k:sum(r['surface_checks'][k] for r in data['views']) for k in data['views'][0]['surface_checks']})

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('session',nargs='+')
    p.add_argument('--save',action='store_true')
    a=p.parse_args()
    reference=None
    for tag in a.session:
        path=(COLD/tag).resolve(strict=True)
        if path.parent!=COLD:raise ValueError('Use a local replay')
        r=report(path)
        if reference and r['samples']!=reference:raise ValueError('Camera inputs differ')
        reference=r['samples']
        display(r)
        if a.save:
            with (path/'pacing.json').open('x') as f:json.dump(r,f,indent=2)
