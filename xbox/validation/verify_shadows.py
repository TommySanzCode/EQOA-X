"""Hold the recorded Halas views and compare only the shadow pass in xemu."""
from pathlib import Path
from statistics import median
import argparse,json,time
import numpy as np
from PIL import Image
from verify_replay import ROOT,request,diff

def measure(name,tag,previous):
    status=json.loads((ROOT/tag/'status.json').read_text())
    meta=json.loads((ROOT/name/'build.json').read_text())
    if status['status']!='running' or meta['start']!='replay' or status['sha256']!=meta['disc']:
        raise ValueError('Expected the named offline rendering fixture')
    folder=ROOT/tag/status['capture']
    report=folder/'shadows.json'
    if report.exists():raise FileExistsError(report)
    ref=json.loads((ROOT/tag/previous/'replay.json').read_text()) if previous else None
    if ref and meta['samples']!=ref['samples']:raise ValueError('Scene inputs differ')
    def shot(button=None):
        path=Path(request(ROOT,tag,[dict(buttons=[button],hold=.25,gap=.2)] if button else []))
        if path.parent!=folder:raise ValueError('Image in unexpected folder')
        return path
    def settled(k):
        limit=time.monotonic()+25
        while time.monotonic()<limit:
            rows=[]
            for line in (folder/'startup.jsonl').read_text().splitlines()[-18:]:
                try:r=json.loads(line)
                except json.JSONDecodeError:continue
                if r.get('scene')!=k or not r.get('controller',{}).get('ready') or r['timing'].get('texture_loads'):
                    rows.clear()
                else:rows.append(r)
            if len(rows)>=6:
                return shot(),{key:median(r['timing'][key] for r in rows[-6:]) for key in rows[-1]['timing']}
            time.sleep(.1)
        raise TimeoutError(f'No settled view {k}')
    rows=[]
    for i,sample in enumerate(meta['samples']):
        if i:shot('x')
        before,on=settled(20+i)
        shot('down')
        without,off=settled(84+i)
        shot('down')
        after,_=settled(20+i)
        stable=diff(before,after)
        control=diff(without,ROOT/tag/previous/ref['views'][i]['image']) if ref else None
        with Image.open(before) as a,Image.open(without) as b:
            d=np.array(a.convert('RGB'),dtype=np.int16)-np.array(b.convert('RGB'),dtype=np.int16)
        y,x=np.where(np.any(d!=0,axis=2))
        row=dict(sample=sample['file'],on=before.name,off=without.name,repeat=after.name,stable=stable,
                 pixels=len(x),lighter=int(np.any(d>0,axis=2).sum()),reference=control,
                 added_triangles=on['triangles']-off['triangles'],draw_calls=on['batches']-off['batches'],
                 cost_ms=on['fx']-off['fx'],timing=[on,off])
        if len(x):row['bounds']=list(map(int,[x.min(),y.min(),x.max(),y.max()]))
        print(i,len(x),'pixels',row['lighter'],'lighter',row['added_triangles'],'triangles',
              row['draw_calls'],'batches',stable,control,flush=True)
        rows.append(row)
    result={'name':name,'disc':meta['disc'],'prior':previous,'views':rows}
    report.write_text(json.dumps(result,indent=2)+'\n')
    for row in rows:
        if row['stable']['count'] or row['lighter'] or (row['reference'] or {}).get('count'):
            raise SystemExit('Unexpected change in a fixed view')
        if ref and not (row['pixels']>0 and row['draw_calls']>0):
            raise SystemExit('Expected a visible shadow in this comparison')
    print(folder.name)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('fixture')
    cli.add_argument('--tag',default='cold')
    cli.add_argument('--against')
    a=cli.parse_args()
    measure(a.fixture,a.tag,a.against)
