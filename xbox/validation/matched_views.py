"""Pair four legacy Halas views with two recorded routes per gameplay world."""
import argparse
import json
from pathlib import Path
from scene_disc import compare,HERE

def frames(folder,legacy,prefix):
    rows=[json.loads(line) for line in (folder/'startup.jsonl').read_text().splitlines()]
    samples={r['sample']['scene']:r for r in rows if 'sample' in r}
    files=[legacy/('field-%04d.bin'%j) for j in [7,16,28,47]]
    regions=set()
    for i in range(12):
        visit=json.loads((folder/('%s-%02d.json'%(prefix,i))).read_text())
        if not visit['motion'] or len(visit['passes'])!=2:raise ValueError('incomplete route')
        w,z=visit['point']['world'],visit['point']['zone']
        regions.add((w,z))
        # Retain a demanding view on each route for paired image comparisons.
        def rank(v):
            r=samples[v['file']]['timing']
            return r['vertices'],r['triangles']
        selected=max([v for p in visit['passes'] for v in p['views'] if v['world']==w and v['ok'] and not v['errors']],key=rank)
        print(i,w,z,selected['file'],rank(selected),flush=True)
        files.append(folder/selected['file'])
    if len(regions)!=12 or set(w for w,z in regions)!=set(range(6)):raise ValueError('Need six worlds')
    return files

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    p.add_argument('folder',type=Path)
    p.add_argument('legacy',type=Path)
    p.add_argument('--prefix',default='safe')
    p.add_argument('--media',type=Path)
    a=p.parse_args()
    if not a.name.isalnum():raise ValueError('Use a new short test name')
    compare(a.name,frames(a.folder,a.legacy,a.prefix),media=a.media)
