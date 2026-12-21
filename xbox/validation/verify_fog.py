"""Detect a missing NV2A fog contribution on actual captured Xbox output.

Test-only controls keep the view and scene identical. A fully fogged
opaque surface must reproduce the probe colour regardless of illumination.
The natural range should leave near surfaces intact.
"""
from pathlib import Path
from verify_replay import ROOT,request,diff
from PIL import Image
import argparse,json,time
import numpy as np
def verify(name,tag):
    status=json.loads((ROOT/tag/'status.json').read_text())
    meta=json.loads((ROOT/name/'build.json').read_text())
    if status['status']!='running' or meta['start']!='replay' or status['sha256']!=meta['disc']:
        raise ValueError('Expected a running offline rendering fixture')
    folder=ROOT/tag/status['capture']
    report=folder/'fog.json'
    if report.exists():raise FileExistsError(report)
    def shot(key=None):
        p=Path(request(ROOT,tag,[dict(buttons=[key],hold=.28,gap=.22)] if key else []))
        assert p.parent==folder
        return p
    def ready(scene):
        limit=time.monotonic()+40
        while time.monotonic()<limit:
            rows=[]
            for line in (folder/'startup.jsonl').read_text().splitlines()[-18:]:
                try:r=json.loads(line)
                except json.JSONDecodeError:continue
                if r.get('scene')==scene and r.get('controller',{}).get('ready') and not r['timing']['texture_loads']:
                    rows.append(r)
                else:rows.clear()
            # Wait for a neutral pad sample after USB enumeration on boot.
            if len(rows)>=(15 if scene==20 else 4):return shot(),rows[-1]['timing']['triangles']
            time.sleep(.09)
        raise TimeoutError(f'No settled view {scene}')
    def rgb(p):
        with Image.open(p) as im:return np.asarray(im.convert('RGB'),dtype=np.int16)
    result=[]
    for i,sample in enumerate(meta['samples']):
        if i:shot('x')
        paths,counts=[],[]
        for control in range(7):
            if control:shot('left')
            path,n=ready(20+i+128*(control%6))
            paths.append(path);counts.append(n)
        natural,colour,black,regional,neutral,off,repeat=map(rgb,paths)
        full=np.any(black!=colour,axis=2)
        covered=np.all(abs((colour-black)-[255,64,191])<=1,axis=2)
        response=regional-neutral
        effect=np.max(response,axis=2)>0
        unchanged=np.all(off==natural,axis=2)
        repeated=np.any(natural!=repeat,axis=2)
        row=dict(sample=sample['file'],images=[p.name for p in paths],triangles=counts,
                 full_fog_pixels=int(full.sum()),solid_reference=int(covered.sum()),
                 highest_response=response.max((0,1)).tolist(),regional_pixels=int(effect.sum()),
                 unchanged_near=int((covered&unchanged).sum()),repeat_changes=int(repeated.sum()),
                 no_fog_changes=int((~unchanged).sum()))
        result.append(row)
        print(i,counts[0],row['solid_reference'],'solid',row['regional_pixels'],'range',
              row['highest_response'],'peak',row['repeat_changes'],'unstable',flush=True)
    report.write_text(json.dumps(dict(name=name,disc=meta['disc'],views=result),indent=2)+'\n')
    if any(len(set(r['triangles']))!=1 or r['solid_reference']<10000 or
           r['repeat_changes'] or r['unchanged_near']<5000 for r in result):
        raise ValueError("fog probe failed or scene changed")
    print('Stable full fog colour and near control',folder.name)
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('name')
    cli.add_argument('--tag',default='cold')
    args=cli.parse_args()
    verify(args.name,args.tag)
