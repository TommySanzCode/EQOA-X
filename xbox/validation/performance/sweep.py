"""Drive the actual game scene selector against converted data, no host or emulator."""
from areas import survey, WORLDS
from probe import *

def camera_list():
    for w in WORLDS:yield from survey(w)
def run(exe,tag,rows,cap=0):
    log=execute(exe,tag,[r[:7]+[cap,2] for r in rows])
    names=[p['tag'] for p in log if p['step']=='1']
    missing=set(r[0] for r in rows)-set(names)
    assert len(log)==2*len(rows),(len(missing),list(missing)[:10])
    return {r['tag']:r for r in log if r['step']=='1'}
def summary(a,b,worlds=WORLDS):
    result=[]
    assert set(a)==set(b)
    for world in [*worlds,'all']:
        keys=[k for k in a if world=='all' or int(a[k]['world'])==world]
        assert keys
        row=[world,len(keys)]
        def vals(data,col):
            return [int(data[k][col]) for k in keys]
        for col in ['verts','calls','tris','passes','read_kib','reads']:
            row.extend(sum(vals(t,col)) for t in (a,b))
        row.extend(max(vals(t,'verts')) for t in (a,b))
        row.append(sum(float(b[k]['far'])<float(a[k]['far']) for k in keys))
        result.append(row)
    return result
def table(name,rows):
    with (W/f'{name}.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['world','views',*(k+v for k in 'verts calls tris passes read_kib reads max_verts'.split() for v in ('_before','_after')),'shorter'])
        out.writerows(rows)
def main(tag,old,new):
    rows=list(camera_list())
    print('views',len(rows),'zones',len(set(r[0].split('s')[0] for r in rows)),flush=True)
    a=run(old,'full-old',rows)
    for cap in (0,160,96,72):
        group=f'full-{tag}-{cap}'
        b=run(new,group,rows,cap)
        stats=summary(a,b)
        table('summary-'+group,stats)
        print(group,stats[-1],flush=True)
if __name__=='__main__':
    old=build('old',BASE)
    new=build('current',X/'src')
    main('current',old,new)
