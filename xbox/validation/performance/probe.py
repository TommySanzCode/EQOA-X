"""PC-only use of the Xbox world decoder, BSP, portals, placement, LOD and selection."""
from pathlib import Path
import sys,subprocess,os,shutil,csv,math
A=Path(__file__).resolve().parent
V=A.parent
X=V.parent
W=Path(os.environ.get('EQOAX_PROBE_WORK',X/'dist/work-0.15.0-next-r3/performance')).resolve()
B=Path(os.environ.get('EQOAX_GAME',X/'dist/iso-builds/0.15.0-next-r2/EQOA')).resolve()
BASE=Path(os.environ.get('EQOAX_REFERENCE_SRC',W/'src-r2')).resolve()
P=X.parent
N=P/'reverse_engineering/native_prototype/zone_walk_link'
cc=Path(os.environ.get('EQOAX_MINGW','C:/msys64/mingw64/bin')).resolve()
env=dict(os.environ,PATH=str(cc)+os.pathsep+os.environ['PATH'])
def build(tag,source,harness='views.cpp'):
    assert (source/'region.cpp').is_file(),source
    target=(W/tag).resolve()
    assert target.parent==W.resolve() and target!=source.resolve()
    target.mkdir(exist_ok=True,parents=True)
    # The including file's own directory takes precedence for quoted headers.
    for f in source.glob('*'):
        if f.is_file() and f.suffix in ('.cpp','.inc','.h','.hpp','.c'):
            shutil.copyfile(f,target/f.name)
    def patch(name,f,g):
        p=target/name
        s=p.read_text()
        assert s.count(f)==1,(name,f)
        p.write_text(s.replace(f,g))
    if harness=='views.cpp':patch('disk.hpp','DWORD got=0;','extern void probe_read(unsigned);\n        probe_read(n); DWORD got=0;')
    if harness=='depth_capture.cpp':
        # Also record a fully deferred mesh. The recorder verifies each
        # queued water triangle against its original before counting it.
        patch('region.cpp','if(p.kind||!queue_water(call))draw_model(&call);',
              'if(!p.kind)queue_water(call);draw_model(&call);')
    base=(V/'walk_test.cpp').read_text().split('void draw_model(')[0]
    extra=[]
    if harness=='views.cpp' and 'media_entry_cost' in (target/'media.h').read_text():
        extra.append('-DTEST_ENTRY_COST')
    if harness in ('selector.cpp','traffic.cpp') and 'media_horizon(' in (target/'sky.h').read_text():
        extra.append('-DTEST_HORIZON')
    if harness=='traffic.cpp':
        from traffic import companion
        extra+=companion(target)
        base=base.replace('void video_flush_textures(unsigned){}','void traffic_clear();void video_flush_textures(unsigned kind){if(kind==MEDIA_WORLD)traffic_clear();}')
    (target/'test.cpp').write_text(base+(A/harness).read_text())
    includes=[target,A,V,X/'input',N,P/'include']
    args=[cc/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off','-DNOMINMAX','-DWIN32_LEAN_AND_MEAN',*['-I'+str(a) for a in includes],'test.cpp','media.cpp','walk_bridge.cpp','sky.cpp',*extra,'-o','test.exe']
    subprocess.run(args,env=env,cwd=target,check=True)
    return target/'test.exe'
def sample():
    for i,(x,y,z) in enumerate([(4861.5,64,4760),(4861.5,64,4705),(4861.5,64,4675),(4861.5,64,4650),(4861.5,64,4630),(4861.5,64,4605),(4861.5,79,4500),(4894,54,4660),(4895,56,4620),(4895,56,4598),(4895,61,4550),(25332,57,15751),(25050,74,15900)]):
        for j in range(8):
            yield [f'c{i}a{j}',0,x,y,z,(j-2)*math.pi/4,-.11,0,3]
def execute(exe,tag,lines,trace=''):
    inputs=W/(tag+'.txt')
    inputs.write_text(''.join(' '.join(map(str,r))+'\n' for r in lines))
    results=W/(tag+'.csv')
    with (W/(tag+'-meshes.log')).open('w') as err:
        subprocess.run([exe,inputs,results,trace],check=True,cwd=B,env=env,stderr=err)
    with results.open() as f:return list(csv.DictReader(f))
if __name__=='__main__':
    exe=build('old',BASE)
    rows=execute(exe,'first',sample(),'c1a0')
    for i in range(13):
        views=[r for r in rows if r['tag'].startswith(f'c{i}a') and r['step']=='2']
        if views:
            r=max(views,key=lambda r:int(r['verts']))
            print(*(r[k] for k in 'tag x y z room flags near far calls verts terrain tris passes geo_kib tex_kib reads read_kib'.split()),'min',min(int(r['verts']) for r in views))
