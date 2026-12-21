"""Check the depth-limited trial against a base-only reference on the same Xbox sampler."""
import argparse
import json
import numpy as np
from PIL import Image
from report_graphics import read, replay, check, COLD, LAB

def rgb(tag,v):
    with Image.open(COLD/tag/v['image']) as pic:return np.asarray(pic.convert('RGB'),dtype=np.int16)

def compare(baseline,new,forced):
    tags=[baseline,new,forced]
    records=[replay(k) for k in tags]
    check(records[0]['samples']==records[1]['samples']==records[2]['samples'],'Different scene')
    check(read(LAB/records[-1]['name']/'build.json')['lod_trial']=='full','Need base-only reference')
    result=[]
    for i,row in enumerate(zip(*[r['views'] for r in records],strict=True)):
        a,b,c=[rgb(t,v) for t,v in zip(tags,row)]
        native=np.abs(c-a)
        trial=np.abs(c-b)
        original=native.max(axis=2)
        adjusted=trial.max(axis=2)
        change=np.abs(a-b).max(axis=2)
        result.append(dict(camera=i,changed=int((change!=0).sum()),extent=int((original!=0).sum()),
                           better=int((adjusted<original).sum()),worse=int((adjusted>original).sum()),
                           native_error=int(native.sum()),trial_error=int(trial.sum()),
                           max_extra=int((trial-native).max()),max_change=int(change.max()),
                           outside=int(((original==0)&(adjusted>1)).sum())))
    totals={k:sum(v[k] for v in result) for k in result[0] if not k.startswith('max') and k!='camera'}
    totals['reduction_pct']=round(100*(1-totals['trial_error']/totals['native_error']),3)
    return dict(captures=tags,views=result,totals=totals)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for s in ('baseline','current','reference'):p.add_argument(s)
    p.add_argument('--out')
    a=p.parse_args()
    obj=compare(a.baseline,a.current,a.reference)
    for r in obj['views']:
        print(r['camera'],r['changed'],r['better'],r['worse'],r['max_extra'],r['native_error'],r['trial_error'])
    print(obj['totals'])
    if a.out:
        with open(a.out,'x') as f:json.dump(obj,f,indent=2)
