"""Replay Halas placement traces with 14m and current Xbox stream management.
First run check_region14n.py --full-sweep. This is a CPU comparison only.
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
q=Path(__file__).resolve().parent
src=q.parent/'src'
old=q/'runs/boot-focus/fix14m/records/reviewed'
data=q.parent/'dist/playtests/Build-05/EQOA/data'
tools=Path('C:/msys64/mingw64/bin')
env=dict(os.environ,PATH=str(tools)+os.pathsep+os.environ['PATH'])

def section(text,a,b):
    i=text.index(a)
    return text[i:text.index(b,i)]

# Reuse the validated scenery recorder. Override only the two GPU banks,
# their upload routine and the debug counters. Resolve each index back into
# position, RGBA and UV so valid changes of address don't affect the digest.
SIM=r'''
#include "scenery_pages.h"
#include "page_gap.h"
static SceneryPages placed_pages;
static Vertex *gpu,*primary_vertices,*spill_vertices;
static unsigned gap_budget,stream_stride=sizeof(LitVertex);
static unsigned long long uploaded,holes,positions,lower,peak,draws,vertices,skipped,rolled;
static unsigned long long hash;
static void record(const void *data,unsigned n){
    const unsigned char *p=data;
    assert(n%4==0);
    for(unsigned j=0;j<n;j+=4){
        uint32_t word;
        memcpy(&word,p+j,4);
        hash=(hash^word)*1099511628211ULL;
    }
}
#include "surface_order.h"
static uint64_t screen[12][16],mesh_hash,permutation;
static unsigned queued_piece;
static int schedule_pending(void);
static void record_piece(const Surface *s,unsigned tint,TileRange box,const uint16_t *ix,unsigned n,unsigned base){
    // Keep only the state in same_world_material. UV transforms and offsets
    // are already represented by the actual vertices. Within any touched
    // tile, every piece must remain in exactly the same order across builds.
    unsigned long long saved=hash;
    hash=14695981039346656037ULL;
    uint32_t state[]={s->texture,s->offset,s->bytes,s->width,s->height,s->mips,
                      s->wrap,s->blend,s->alpha,s->flags,tint,n};
    record(state,sizeof state);record(s->rgba,4);record(s->emissive,4);
    for(unsigned j=0;j<n;j++){
        assert(base+ix[j]<gpu_next);
        record(gpu+base+ix[j],sizeof(Vertex));
    }
    for(unsigned y=box.top;y<=box.bottom;y++)for(unsigned x=box.left;x<=box.right;x++)
        screen[y][x]=(screen[y][x]^hash)*1099511628211ULL;
    hash=saved;
}
static void observe(unsigned ix){
    assert(ix<gpu_next);
    if(queued_piece){
        uint64_t saved=hash;hash=mesh_hash;
        record(&gpu[ix],sizeof(Vertex));mesh_hash=hash;hash=saved;
    }else record(&gpu[ix],sizeof(Vertex));
    vertices++;
}
static void wait_and_wrap(void){
    video_world_done();
    if(gpu==primary_vertices)gpu=spill_vertices;
    else {pages_wrap(&placed_pages,1);rolled++;}
    gpu_next=stream_first(stream_stride);flushes++;
}
'''
DRIVER=r'''
static int schedule_pending(void){return schedule.pieces!=0;}
static struct Model {
    Place p;
    unsigned at;
    Mesh *mesh;
} models[4096];
static unsigned len;
static Vertex banks[2][65536];
static struct Model *find(Place p,unsigned at,unsigned size,FILE *geo){
    for(unsigned i=0;i<len;i++)
        if(at==models[i].at&&!memcmp(&p,&models[i].p,sizeof p))return models+i;
    assert(len<4096);
    struct Model *o=models+len++;
    o->p=p;o->at=at;o->mesh=malloc(size);
    assert(o->mesh&&!fseek(geo,at,SEEK_SET)&&fread(o->mesh,1,size,geo)==size);
    assert((char*)(mesh_indices(o->mesh)+o->mesh->indices)-(char*)o->mesh==size);
    return o;
}
int main(int argc,char **argv){
    assert(argc==4&&sizeof(Place)==72);
    FILE *trace=fopen(argv[1],"rb"),*geo=fopen(argv[2],"rb"),*out=fopen(argv[3],"wb");
    assert(trace&&geo&&out);
    primary_vertices=banks[0];spill_vertices=banks[1];
    for(int n=-128;n<256;++n)shade_ratio[n+128]=n/127.f;
    available=15000;
    lighting=(SceneWeather){.ambient={.3,.2,.22},.sun={.2,.15,.16},.light_dir={.3,.5,.8},.lights=1};
    for(unsigned frame=0;frame<500;frame++){
        RwlFrame view={0};unsigned count=0;
        assert(fread(&count,4,1,trace)==1);
        assert(fread(view.camera_origin,4,3,trace)==3);
        assert(fread(view.view,4,16,trace)==16);
        assert(fread(view.projection,4,16,trace)==16);
        assert(fread(view.combined,4,16,trace)==16);
        float *eye=view.camera_origin;
        lighting.point[0]=(SceneLight){{eye[0],eye[1]+3,eye[2]},.05f,{1,.69f,.36f}};
        // Exercise a changing light and the normal static lighting case.
        if(frame%30==0)lighting.sun[0]+=.001f;
        memcpy(m_view,view.view,64);start_world_groups(&view);
        ticks=frame*33;gpu=primary_vertices;gpu_next=stream_first(stream_stride);
        pages_begin(&placed_pages);gap_budget=4096;
        hash=14695981039346656037ULL;
        memset(screen,0,sizeof screen);permutation=0;
        for(unsigned i=0;i<count;++i){
            unsigned at,size;uint64_t mask;Place p;
            assert(fread(&at,4,1,trace)&&fread(&size,4,1,trace)&&fread(&mask,8,1,trace));
            assert(fread(&p,sizeof p,1,trace));
            struct Model *o=find(p,at,size,geo);
            Draw d={.kind=MEDIA_WORLD,.mesh=o->mesh,.place=&o->p,.geometry_offset=at,
                    .tint=0xffffffffu,.deferred=mask};
            if(!p.kind&&o->mesh->passes&&surfaces(o->mesh)[0].blend==3){skipped++;continue;}
            unsigned was=gpu_next;
            vertex_page();
            if(gpu_next>=was)holes+=gpu_next-was;
            if(!draw_scenery(&d,NULL)){video_world_done();skipped++;continue;}
            draws++;
        }
        video_world_done();
        memset(gpu,0xC2,4*sizeof(Vertex));
        record(screen,sizeof screen);record(&permutation,sizeof permutation);
        assert(fwrite(&hash,8,1,out));
        positions+=gpu_next+(gpu==spill_vertices?65536:0);
        if(gpu==spill_vertices)lower++;
        if(gpu_next>peak)peak=gpu_next;
    }
    assert(fgetc(trace)==EOF);
    fclose(out);
    printf("%llu draws, %llu skipped, %llu vertex references, %llu bulk copied, %llu padding, %llu spill frames, %llu waits, %llu end positions, %u materials\n",
        draws,skipped,vertices,uploaded,holes,lower,rolled,positions,materials);
}
'''

def check(folder,work,trace=None):
    code=(folder/'video.c').read_text()
    probe=(q/'check_scenery.c').read_text().split('// Independent scalar reference')[0]
    parts=[('typedef struct Vertex ','#define MASK'),
        ('static float camera_depth(', 'typedef struct {unsigned char *base; unsigned used'),
        ('typedef float Axes ','// Defer skinning')]
    (work/'renderer.inc').write_text('\n'.join(section(code,a,b) for a,b in parts))
    probe=probe.replace('static Vertex buffer[65536];','')
    probe=probe.replace(section(probe,'static void wait_and_wrap','static unsigned emit'),SIM)
    probe=probe.replace('buffer[','gpu[').replace('buffer+gpu_next','gpu+gpu_next')
    probe=probe.replace('materials++;','if(!schedule_pending()){record(s,sizeof *s);record(&tint,4);}materials++;')
    probe=probe.replace('unsigned before=writes;','unsigned before=writes=0;')
    probe=probe.replace('assert(writes>before','for(unsigned i=0;i<writes;i++)observe(data[i]);assert(writes>before')
    probe=probe.replace('assert(n<=768','writes=0;assert(n<=768')
    probe=probe.replace('data[writes++]=frame_index_words[i];','observe(frame_index_words[i]);')
    probe=probe.replace('bulk_calls++;','bulk_calls++;uploaded+=count;')
    probe=probe.replace(section(probe,'static inline uint32_t placed_lit_version','#define POSE_CACHE'),
        section(code,'static inline uint32_t placed_lit_version','static void material(')
            .replace('gap_budget-=gap;','holes+=gap;gap_budget-=gap;'))
    # Identify each queued range in the real submission loop, after batching.
    group=(folder/'scenery_groups.inc').read_text()
    group=group.replace('uint16_t next;', 'uint16_t next; TileRange trace_box;')
    group=group.replace('(WorldPiece){ix,start,s->indices,0}', '(WorldPiece){ix,start,s->indices,0,box}')
    group=group.replace('open=draw_segment(','''record_piece(&g->pass,g->tint,p->trace_box,p->ix,p->count,p->start);
            queued_piece=1;mesh_hash=0;
            open=draw_segment(''').replace('p->next!=0);','p->next!=0);queued_piece=0;permutation+=mesh_hash;')
    assert 'record_piece(&g' in group and 'permutation+=' in group
    (work/'scenery_groups.inc').write_text(group)
    (work/'scenery.inc').write_text((folder/'scenery.inc').read_text())
    budget=section(code,'gap_budget=spill_vertices?',':0;').split('?')[1]
    assert budget.isdigit()
    probe+=section(code,'static void vertex_page(', '#include "ground_stream.inc"')+DRIVER.replace('gap_budget=4096;',f'gap_budget={budget};')
    (work/'run.c').write_text(probe)
    exe=work/'run.exe'
    subprocess.run([tools/'gcc.exe','-std=gnu11','-O2','-ffp-contract=off','-fno-fast-math','-DTEST_NEAR_LAYERS',
                    '-I',folder,'-I',q.parents[1]/'include','-I',work,work/'run.c','-o',exe],env=env,check=True)
    result=work/'views.bin'
    subprocess.run([exe,trace or q/'runs/14n/halas-all.bin',data/'w0.geo',result],env=env,check=True)
    return result.read_bytes()

if __name__=='__main__':
    with TemporaryDirectory() as d:
        work=Path(d)
        a=check(old,work)
        b=check(src,work)
        assert len(a)==len(b)==4000
        diff=[i//8 for i in range(0,len(a),8) if a[i:i+8]!=b[i:i+8]]
        assert not diff,diff[:10]
        print('PASS, 500 views match by ordered tile, including resolved vertices and material state.')
