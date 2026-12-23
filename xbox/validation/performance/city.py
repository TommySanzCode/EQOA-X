"""Offline city replay with at most 47 nearby seed NPCs. No profile or live world."""
from probe import *
from streets import points
import sqlite3
def people(route=None):
    seed=Path(os.environ.get('EQOAX_NPC_SEED',X/'server/local/eqoa.db'))
    if not seed.is_file():raise SystemExit('Set EQOAX_NPC_SEED to an offline community seed database.')
    uri=seed.resolve().as_uri()+'?mode=ro&immutable=1'
    index={i:[]for i in range(6)}
    with sqlite3.connect(uri,uri=True) as con:
        for record in con.execute('select world,id,modelid,x_coord,y_coord,z_coord,size,facing,primary_weapon,secondary_weapon from npcs where world between 0 and 5 and modelid<>0 order by id'):
            index[record[0]].append(record[1:])
    if callable(route):route=route(index)
    for p in (points() if route is None else route):
        x,y,z=p[2:5]
        chosen=sorted(((a-x)**2+(b-y)**2+(d-z)**2,row) for row in index[p[1]]
            for a,b,d in [row[2:5]] if abs(a-x)<125 and abs(d-z)<125 and abs(b-y)<125)
        selected=[r for dist,r in chosen[:47] if dist<=125**2]
        assert selected
        yield p[:7]+[len(selected)]
        for key,model,a,b,d,sz,h,i,j in selected:
            yield [key,model&0xffffffff,a,b,d,sz or 1,(h or 0)*math.pi/128,(i or 0)&0xffffffff,(j or 0)&0xffffffff]
def compile_replay(tag,source,verify=False):
    assert tag and all(t.isalnum() or t in '_-' for t in tag)
    target=W/('people-'+tag)
    target.mkdir(exist_ok=True,parents=True)
    for f in source.glob('*'):
        if f.is_file()and f.suffix in ('.cpp','.inc','.h','.hpp','.c'):
            shutil.copyfile(f,target/f.name)
    base=(V/'walk_test.cpp').read_text().split('void draw_model(')[0]
    (target/'replay.cpp').write_text(base+(A/'city.cpp').read_text())
    if verify:
        # Only the test binary sees this independent 640x480 CPU rasterizer.
        raster=(V/'freeport_depth.cpp').read_text().split('int main(')[0]
        raster=raster[raster.index('constexpr unsigned W='):]
        (target/'opaque.inc').write_text(raster)
        stage=target/'region.cpp'
        code=stage.read_text()
        expr='actor_hidden(lo,hi)' if 'return actor_hidden(lo,hi);' in code else 'covers.hidden(lo,hi)'
        src='return '+expr+';'
        assert code.count(src)==1
        stage.write_text(code.replace(src,'return proof::checked(lo,hi,'+expr+');'))
        file=target/'replay.cpp'
        replay=file.read_text().replace('#include "region.cpp"','#include "actor_oracle.inc"\n#include "region.cpp"')
        replay=replay.replace('++draws;', 'proof::surface(d);++draws;')
        replay=replay.replace('auto *in=fopen','''proof::rows=fopen(argv[3],"w"); assert(proof::rows);
    fputs("tag,id,skip,tested,open,z,left,top,right,bottom,same,mesh,x,y,at\\n",proof::rows);
    auto *in=fopen''')
        replay=replay.replace('media_render(eye','if(k==2)proof::begin(tag,world,v.combined);\n            media_render(eye')
        replay=replay.replace('media_render_water();','proof::recording=false;media_render_water();')
        replay=replay.replace('actors_begin(12500','proof::checking=k==11;\n            actors_begin(12500')
        replay=replay.replace('i<n;i++)actors_submit(a+i);','i<n;i++){proof::instance=a[i].instance;actors_submit(a+i);}')
        replay=replay.replace('fclose(in);','fclose(in);fclose(proof::rows);fclose(proof::geo);')
        file.write_text(replay)
    flags=['-O2','-fno-fast-math','-ffp-contract=off','-DNOMINMAX','-DWIN32_LEAN_AND_MEAN']+['-I'+str(y)for y in [target,A,V,X/'input',X/'content',N,P/'include']]
    if (source/'actor_cover.hpp').is_file():flags.append('-DTEST_ACTOR_COVER')
    units=[P/'src'/f'eqoa_{u}.c'for u in ['actions','player','set_animation','playback','skin']]
    subprocess.run([cc/'gcc.exe','-std=gnu11',*flags,'-c',*units],cwd=target,env=env,check=True)
    subprocess.run([cc/'g++.exe','-std=gnu++17',*flags,'replay.cpp','actors.cpp','media.cpp','walk_bridge.cpp','sky.cpp',*list(target.glob('*.o')),'-o','city.exe'],cwd=target,env=env,check=True)
    return target/'city.exe'
def main(tag,source,verify=False,travel=False):
    from crowd_route import route
    exe=compile_replay(tag,source,verify)
    if travel:tag+='-walk'
    data=W/('people-'+tag+'.dat')
    data.write_text(''.join(' '.join(str(v)for v in values)+'\n'for values in people(route if travel else None)))
    for depth in ((0,96,72) if travel else (96,72)):
        with (W/f'people-{tag}-{depth}.csv').open('w') as out:
            subprocess.run([exe,data,str(depth),W/f'coverage-{tag}-{depth}.csv'],cwd=B,env=env,check=True,stdout=out)
if __name__=='__main__':
    tag=sys.argv[1]
    main(tag,BASE if tag in ('r4','reference') else X/'src' if tag=='current' else W.parent/('test-'+tag),'--coverage' in sys.argv,'--travel' in sys.argv)
