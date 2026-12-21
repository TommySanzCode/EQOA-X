"""Sample the selected Xbox display buffer while a fixed scene repeats."""
from pathlib import Path
from collections import Counter
import argparse,json,time
from PIL import Image,ImageChops
from verify_replay import ROOT
from console_run import request

def check(fixture,reference,n,tag='cold',series=0):
    state=json.loads((ROOT/tag/'status.json').read_text())
    meta=json.loads((ROOT/fixture/'build.json').read_text())
    if not meta.get('profile') or state['status']!='running' or state['sha256']!=meta['disc']:
        raise ValueError('Use a running profiled fixture')
    out=ROOT/tag/state['capture']
    ref=ROOT/tag/reference
    baseline=json.loads((ref/'replay.json').read_text())
    sample=meta['samples'][0]
    k=baseline['samples'].index(sample)
    view=baseline['views'][k]
    if view['stable']['count']:raise ValueError('Unstable reference')
    expected=Image.open(ref/view['image']).convert('RGB')
    def trace():
        rows=[]
        for line in (out/'startup.jsonl').read_text().splitlines():
            try:r=json.loads(line)
            except json.JSONDecodeError:continue
            if r.get('scene')==20 and r.get('timing',{}).get('texture_loads')==0:rows.append(r)
        return rows
    limit=time.monotonic()+50
    while len(trace())<8:
        if time.monotonic()>limit:raise TimeoutError('No warm scene')
        time.sleep(.3)
    entries=[]
    report=out/(f'scanout-{series}.json' if series else 'scanout.json')
    if report.exists():raise FileExistsError(report)
    for i in range(n):
        path=Path(request(ROOT,tag,[]))
        if path.parent!=out:raise ValueError('Capture changed')
        obs=json.loads(path.with_suffix('.json').read_text())
        swap=obs['cpu']['swap']
        d=ImageChops.difference(Image.open(path).convert('RGB'),expected).getbbox()
        row=dict(image=path.name,shown=swap['displayed'],drawing=swap['back_index'],
                 sequence=swap['vbl_counter'],diff=d)
        entries.append(row)
        if d:print('Different',i,row,flush=True)
        if (i+1)%100==0:print(i+1,'captured',trace()[-1].get('flip'),flush=True)
    flip=trace()[-1].get('flip',{})
    classes=Counter((r['shown']==r['drawing'],r['diff'] is not None) for r in entries)
    full=dict(name=fixture,baseline=reference,sample=sample,disc=meta['disc'],last=flip,images=entries)
    report.write_text(json.dumps(full,indent=2)+'\n')
    print(out.name,flip,'(same slot, pixels changed)',classes,flush=True)
    if any(r['diff'] for r in entries) or not flip or flip['busy_start'] or flip['busy_end'] or flip.get('in_world'):
        raise SystemExit(1)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture')
    p.add_argument('--against',default='boot-q7fwsaxa')
    p.add_argument('--count',type=int,default=120)
    p.add_argument('--series',type=int,default=0)
    a=p.parse_args()
    if not 1<=a.count<=1000:p.error('Use 1 to 1000 samples')
    check(a.fixture,a.against,a.count,series=a.series)
