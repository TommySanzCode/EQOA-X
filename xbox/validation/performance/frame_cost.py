"""PC replay of moving geometry and actual actor vertex work. No elapsed time here is Xbox time.
Use the generated headers, seed, previous source and EQOAX variables from README.
No server. The local recorder implements the GPU boundary with host memory only.
"""
from probe import *
import city,statistics,json

def cut(s,a,b):
    i=s.index(a)
    return s[i:s.index(b,i)]
def build_frame(name,source):
    # Build in an isolated copy. The real game binaries are never instrumented.
    target=W/('cpu-'+name)
    target.mkdir(exist_ok=True,parents=True)
    for f in source.iterdir():
        if f.is_file() and f.suffix in ('.cpp','.c','.h','.hpp','.inc'):
            shutil.copyfile(f,target/f.name)
    start=(V/'walk_test.cpp').read_text().split('void draw_model(')[0]
    (target/'replay.cpp').write_text(start+(A/'city.cpp').read_text())
    src=(target/'video.c').read_text()
    host=(A/'traffic.c').read_text().split('void draw_model(')[0]
    host=host.replace('static Vertex model_store[POSE_CACHE];',
        'static union {Vertex clip[POSE_CACHE];LitVertex packed[POSE_CACHE];} vertex_work;')
    host=host.replace('#define model model_store','#define model vertex_work.clip')
    host=host.replace('assert(kind==MEDIA_WORLD&&s->indices&&o&&!paint);','assert(kind==MEDIA_WORLD&&s->indices&&o);')
    host=host.replace('#undef model','')
    pieces=[('typedef struct Vertex ','#define MASK'),('static float camera_depth(', 'typedef struct {unsigned char *base; unsigned used'),
            ('typedef float Axes ','// Defer skinning')]
    (target/'renderer.inc').write_text('\n'.join(cut(src,*p)for p in pieces))
    host+="""
static unsigned drawing_mesh,stream_stride=sizeof(LitVertex);
static float eye_position[3],pulse=1,timer;
void cpu_start(const RwlFrame *v,unsigned t){
    traffic_begin(v);reset_poses();memcpy(eye_position,v->camera_origin,12);
    ticks=t;timer=t*.001f;
}
void cpu_finish(void){video_world_done();__asm__ volatile(""::"r"(gpu):"memory");}
unsigned cpu_count(unsigned index){return scene_stats[index];}
#include "paint.inc"
static void material_ink(unsigned kind,const Surface *s,const Place *p,unsigned tint,const CostumeLayer *layer,TextureInk ink){
    assert(s&&s->indices&&(kind==MEDIA_ACTOR||kind==MEDIA_WORLD));
    ++materials;__asm__ volatile(""::"r"(s):"memory");
}
#define queue_plant(call) (abort(),0)
#define video_ground_done() ((void)0)
#define vertex_stride(size) (stream_stride=(size))
#define sky_more(...) (abort(),0)
#define sky_pass(...) (abort(),0)
#define inks 1
#define brightest(x,y,z) ((x)>(y)?((x)>(z)?(x):(z)):((y)>(z)?(y):(z)))
"""
    host+=cut(src,'static uint16_t slot[','// draw_model has selected')
    host+=cut(src,'#include "actor_spans.h"','#include "ground_stream.inc"')
    host+=cut(src,'void draw_model(const Draw *call){','\n}')+'\n}\n'
    (target/'cpu.c').write_text(host)
    head=(target/'replay.cpp').read_text().split('static unsigned actors_seen')[0]
    head=head.replace('void video_flush_textures(unsigned){}',
                      'void traffic_clear();void video_flush_textures(unsigned kind){if(kind==MEDIA_WORLD)traffic_clear();}')
    head+="""
#include "view_budget.hpp"
extern "C" {
void traffic_init();
void cpu_start(const RwlFrame *,unsigned);
void cpu_finish();
unsigned cpu_count(unsigned);
}
"""
    main=cut((A/'city.cpp').read_text(),'int main(int argc','        float forward[]')
    main=main[:main.index('    puts(')]+'    traffic_init();\n    puts("tag,step,world,objects,vertices,triangles,scenery_us,actors_us,frame_us");\n'+main[main.index('    while(fscanf'):]
    (target/'cpu.cpp').write_text(head+main+(A/'frame_cost.inc').read_text())
    flags=['-O2','-fno-fast-math','-ffp-contract=off','-DNOMINMAX','-DWIN32_LEAN_AND_MEAN']+['-I'+str(y)for y in [target,A,V,X/'input',X/'content',N,P/'include']]
    if (source/'actor_cover.hpp').is_file():flags.append('-DTEST_ACTOR_COVER')
    units=[P/'src'/f'eqoa_{k}.c' for k in ('actions','player','set_animation','playback','skin')]
    for args in [[cc/'gcc.exe','-std=gnu11',*flags,'-c','cpu.c',*units],
                 [cc/'g++.exe','-std=gnu++17',*flags,'cpu.cpp','actors.cpp','media.cpp','walk_bridge.cpp','sky.cpp','cpu.o',*[src.stem+'.o' for src in units],'-o','draw.exe']]:
        subprocess.run(args,env=env,cwd=target,check=True)
    return target/'draw.exe'
def compare(reduce=False):
    from crowd_route import route
    data=W/'cameras.dat'
    data.write_text(''.join(' '.join(str(x)for x in line)+'\n' for line in city.people(route)))
    def read(tag):
        with (W/f'{tag}.csv').open(newline='')as f:return list(csv.DictReader(f))
    pair,source=('distance','current') if reduce else ('combined','reference')
    for k,name in enumerate([source,'current','current',source]):
        dest=W/f'{pair}-{k}.csv'
        cap='72' if reduce and k in (1,2) else '96'
        with dest.open('w') as f:
            subprocess.run([W/('cpu-'+name)/'draw.exe',data,cap,'unused'],env=env,cwd=B,stdout=f,check=True)
        print(name,k,dest.name,flush=True)
    raw=[read(f'{pair}-{k}') for k in range(4)]
    assert all(len(c)==544*8 for c in raw)
    for a,b,c,d in zip(*raw):
        for key in ['tag','step','world']:
            assert len(set(p[key]for p in (a,b,c,d)))==1
        for key in ['objects','vertices','triangles']:
            assert a[key]==d[key]and b[key]==c[key], (a,b,c,d)
    reports={}
    for label,choose in [
        ('all',lambda tag:True),('hall',lambda tag:tag.startswith(('walk2v','walk3v'))),
        ('tower',lambda tag:tag.startswith(('walk4v','walk5v','walk6v'))),
        ('permafrost',lambda tag:tag.startswith('walk7v')),
        *[(f'world{w}',lambda tag,x=w:tag.startswith(f'world{x}c')) for w in range(6)]]:
        result={}
        for field in ('objects','vertices','triangles','scenery_us','actors_us','frame_us'):
            values=[[float(r[field])for r in data if choose(r['tag'])]for data in raw]
            # Report a median per camera movement over both orders.
            def sampled(m,n):
                a,b=values[m],values[n]
                return [statistics.median(a[i:i+8]+b[i:i+8])for i in range(0,len(a),8)]
            r4,r5=sampled(0,3),sampled(1,2)
            result[field]=dict(views=len(r4),r4=round(statistics.mean(r4),2),r5=round(statistics.mean(r5),2),
                               lower=sum(x>y for x,y in zip(r4,r5)),
                               ordered=[round(statistics.median(t),2)for t in values])
        reports[label]=result
    if reduce:
        for test in reports.values():
            for row in test.values():
                row['at96']=row.pop('r4')
                row['at72']=row.pop('r5')
    for label,result in reports.items():
        print(label,result['frame_us'],flush=True)
    (W/(pair+'.json')).write_text(json.dumps(reports,indent=2)+'\n')

def main():
    kind=sys.argv[1]
    if kind in ('compare','distance'):return compare(kind=='distance')
    assert kind in ('reference','current')
    exe=build_frame(kind,BASE if kind=='reference' else X/'src')
    print('Built',exe,flush=True)
if __name__=='__main__':main()
