"""Hold a 64 MiB replay still. Compare the automatic camera against both character controls."""
from pathlib import Path
import argparse
import json
import math
import struct
import time

from verify_replay import ROOT, diff, request


def compare(name,tag):
    meta=json.loads((ROOT/name/'build.json').read_text())
    status=json.loads((ROOT/tag/'status.json').read_text())
    if status['status']!='running' or meta['start']!='replay' or status['sha256']!=meta['disc']:
        raise ValueError('Expected the named isolated rendering fixture')
    folder=ROOT/tag/status['capture']
    report=folder/'camera-report.json'
    if report.exists():raise FileExistsError(report)
    def snap(button=None):
        keys=[dict(buttons=[button],hold=.21,gap=.21)] if button else []
        p=Path(request(ROOT,tag,keys))
        if p.parent!=folder:raise ValueError('Unexpected output')
        return p
    def view(index):
        limit=time.monotonic()+25
        while True:
            rows=[]
            for line in (folder/'startup.jsonl').read_text().splitlines()[-6:]:
                try:rows.append(json.loads(line))
                except json.JSONDecodeError:continue
            if len(rows)>=2 and all(r.get('scene')==index and r['controller']['ready'] and
                    not r.get('timing',{}).get('texture_loads') for r in rows[-2:]):break
            if time.monotonic()>limit:raise TimeoutError(f'No stable scene {index}')
            time.sleep(.12)
        return snap()
    results=[]
    for k,sample in enumerate(meta['samples']):
        data=Path(sample['file']).read_bytes()
        eye=struct.unpack_from('<3f',data,216)
        pos=len(data)-4-344*64
        if struct.unpack_from('<I',data,pos+132)!=(1,):
            raise ValueError('The first figure must be the local character')
        x,y,z=struct.unpack_from('<3f',data,pos+12)
        distance=math.dist(eye,(x,y+1.68,z))
        if k:snap('x')
        automatic=view(20+k)
        snap('a');shown=view(28+k)
        snap('b');hidden=view(36+k)
        snap('up');repeated=view(20+k)
        close=distance<.8
        r=dict(sample=sample['file'],distance=round(distance,6),expect_hidden=close,
               automatic=automatic.name,shown=shown.name,hidden=hidden.name,repeat=repeated.name,
               same=diff(automatic,hidden if close else shown),
               opposite=diff(automatic,shown if close else hidden),
               stable=diff(automatic,repeated))
        print(k,r['distance'],'hidden' if close else 'shown',r['same'],r['opposite'],r['stable'],flush=True)
        results.append(r)
    report.write_text(json.dumps(dict(fixture=name,disc=meta['disc'],capture=folder.name,views=results),indent=2)+'\n')
    if not any(r['expect_hidden'] for r in results) or all(r['expect_hidden'] for r in results):
        raise ValueError('Need both close and far controls')
    if any(r['same']['count'] or r['stable']['count'] or r['opposite']['count']<250 for r in results):
        raise ValueError('Visibility or stability mismatch')
    print('Matched automatic, reference and repeat for all views in',folder.name)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture')
    p.add_argument('--tag',default='cold')
    a=p.parse_args()
    compare(a.fixture,a.tag)
