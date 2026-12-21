"""Compare repeatable field renders on the 64 MiB Xbox profile."""
from pathlib import Path
from statistics import median
import argparse,json,time
from PIL import Image,ImageChops
from console_run import request

ROOT=Path(__file__).resolve().parent/'runs/boot-focus'
def diff(a,b):
    with Image.open(a) as first,Image.open(b) as second:
        if first.size!=(640,480) or first.size!=second.size:raise ValueError('Invalid scanout')
        d=ImageChops.difference(first.convert('RGB'),second.convert('RGB'))
        maximum=max(ch[1] for ch in d.getextrema())
        return dict(maximum=maximum,count=sum(1 for rgb in d.getdata() if max(rgb)) if maximum else 0)

def compare(name,tag,baseline=None,timing_only=False):
    status=json.loads((ROOT/tag/'status.json').read_text())
    meta=json.loads((ROOT/name/'build.json').read_text())
    if status['status']!='running' or meta['start']!='replay' or status['sha256']!=meta['disc']:
        raise ValueError('Use only a running offline rendering fixture')
    folder=ROOT/tag/status['capture']
    if timing_only and (meta.get('deferred_readback') or 'world' in meta['samples'][0]):
        raise ValueError('Time only unmodified recording replays without readback buffers')
    filename='timing.json' if timing_only else 'replay.json'
    report=folder/filename
    if report.exists():raise FileExistsError(report)
    full=dict(name=name,capture=folder.name,disc=meta['disc'],samples=meta['samples'],views=[])
    if baseline:
        ref=json.loads((ROOT/tag/baseline/filename).read_text())
        if ref['samples']!=meta['samples']:raise ValueError('Different scene inputs')
        full['baseline']=baseline
    def snap(steps):
        name=Path(request(ROOT,tag,steps))
        if name.parent!=folder:raise ValueError('Unexpected output')
        return name
    for k,frame in enumerate(meta['samples']):
        if k:request(ROOT,tag,[dict(buttons=['x'],hold=.31,gap=.16)],observe_route=True)
        limit=time.monotonic()+40
        while True:
            rows=[]
            for line in (folder/'startup.jsonl').read_text().splitlines():
                try:r=json.loads(line)
                except json.JSONDecodeError:continue
                if r.get('scene')==20+k and r.get('timing',{}).get('texture_loads')==0:
                    rows.append(r)
            if len(rows)>=16 and rows[-1]['seconds']-rows[-14]['seconds']<5.6 and rows[-1]['controller']['ready']:break
            if time.monotonic()>limit:raise TimeoutError('No 16 warm measurements for scene '+str(k))
            time.sleep(.15)
        sample=rows[-14:]
        if timing_only:
            a,b=sample[0],sample[-1]
            if any(r.get('cost',{}).get('errors') or r['timing']['texture_loads'] for r in sample):
                raise ValueError('Invalid warm measurements')
            fps=(b['presented']-a['presented'])/(b['seconds']-a['seconds'])
            entry=dict(name=frame['file'], first=a['seconds'], last=b['seconds'], fps=round(fps,3),
                       presented=b['presented']-a['presented'],
                       median={key:median(r['timing'][key] for r in sample) for key in a['timing']})
            if baseline:entry['speed_ratio']=round(fps/ref['views'][k]['fps'],3)
            print(k,entry['fps'],'fps',entry['median']['actors'],'actor ms',
                  entry['median']['world'],'scenery ms',flush=True)
            full['views'].append(entry)
            report.write_text(json.dumps(full,indent=2)+'\n')
            continue
        # The guest starts its first transfer only after we select the
        # timing window. Changing cameras disarms capture for the next view.
        first=[dict(buttons=['right'],hold=.32,gap=.24)] if meta.get('deferred_readback') else []
        path=snap(first)
        other=snap([dict(hold=.44,gap=0)])
        if (ROOT/name/'scene_replay.inc').is_file() and 'inspect_frame(' in (ROOT/name/'scene_replay.inc').read_text():
            pair=[json.loads(p.with_suffix('.json').read_text()) for p in (path,other)]
            if any(m.get('inspection')!=20+k for m in pair) or pair[1]['frame']<=pair[0]['frame']:
                raise RuntimeError('Stale or incomplete inspection pair')
        a,b=sample[0],sample[-1]
        fps=(b['presented']-a['presented'])/(b['seconds']-a['seconds'])
        entry=dict(name=frame['file'],image=path.name,other=other.name,first=a['seconds'],last=b['seconds'],
                   fps=round(fps,3),stable=diff(path,other),median={key:median(r['timing'][key] for r in sample) for key in a['timing']})
        if baseline:
            previous=ref['views'][k]
            entry['difference']=diff(ROOT/tag/baseline/previous['image'],path)
            entry['speed_ratio']=round(fps/previous['fps'],3)
        print(k,entry['fps'],'fps',entry['median']['actors'],'actor ms',entry['median']['world'],'scenery ms',
              'in-run',entry['stable'],'vs reference',entry.get('difference'),flush=True)
        full['views'].append(entry)
        report.write_text(json.dumps(full,indent=2)+'\n')
    if timing_only:
        print('Timed',len(full['views']),'cameras, no readback,',folder.name)
        return
    if any(v['stable']['count'] or v.get('difference',{}).get('count') for v in full['views']):
        raise ValueError('One or more pixels changed. Inspect both captures.')
    print('Matched all',len(full['views']),'views',folder.name)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture')
    p.add_argument('--tag',default='cold')
    p.add_argument('--against')
    p.add_argument('--timing-only',action='store_true',help='Never pause or read back the GPU during this run')
    a=p.parse_args()
    compare(a.fixture,a.tag,a.against,a.timing_only)
