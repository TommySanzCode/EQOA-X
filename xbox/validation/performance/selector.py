"""Smoke benchmark of the scene selector on desktop, never a console FPS test."""
from probe import *
from areas import survey,WORLDS
from statistics import median
def tests():
    yield from sample()
    for w in WORLDS:
        for k,r in enumerate(survey(w)):
            if k%13==0:yield r
def test(exe,group,cap):
    rows=[r[:7]+[cap,22] for r in tests()]
    return execute(exe,group,rows)
def costs(rows):
    for k,parts in [('bridge',rows[:88]),('town',rows[88:104]),('global',rows[104:])]:
        t=[float(r['us']) for r in parts]
        print(k,len(t),'median',round(median(t),1),'mean',round(sum(t)/len(t),1),'max',round(max(t),1),'vertices',sum(int(r['verts']) for r in parts))
def run(tag,src):
    print(tag,flush=True)
    exe=build('bench-'+tag,src,'selector.cpp')
    a=test(exe,'cpu-'+tag,0)
    costs(a)
    if (src/'view_budget.hpp').exists():
        b=test(exe,'cpu-'+tag+'-short',160)
        costs(b)
if __name__=='__main__':
    run('r2',BASE)
    run('new',X/'src')
