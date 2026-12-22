"""Compare town visibility and world submissions against the 14m snapshot.

The optional --full-sweep writes 500 views to runs/14n/halas-all.bin. Default
writes 25 of those views to halas.bin. Each view starts with <I3f16f16f16f>
(draw count, eye, view, projection, combined). Each ordinary world draw has
<IIQ72s> (geometry offset, unpadded mesh length, deferred mask, placement).
Repacked water pass records are compared separately in memory.
"""
from pathlib import Path
import os,subprocess,tempfile,sys
FULL="--full-sweep" in sys.argv

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=HERE/'runs/boot-focus/fix14m/records/reviewed'
SRC=HERE.parent/'src'
TOOLS=Path('C:/msys64/mingw64/bin')
ENV=dict(os.environ,PATH=str(TOOLS)+';'+os.environ['PATH'])
DATA=HERE.parent/'dist/playtests/Build-05/EQOA'
TEST=r"""
#include <cassert>
#include "region.cpp"
static FILE *ordered,*sweep;
static bool dump;
static unsigned count;
void put(unsigned n){fwrite(&n,4,1,ordered);}
extern "C" {
void sound_placed(unsigned id,unsigned key,const float*,float){put(1);put(id);put(key);}
void volumes_add(const Place*,const Special*,unsigned zone,unsigned k){put(2);put(zone);put(k);}
void effects_emit(const Place*,const Special*,unsigned zone,unsigned k){put(3);put(zone);put(k);}
void draw_model(const Draw *d){
    if(dump){
        auto m=d->mesh;
        unsigned size=(const char *)(mesh_indices(m)+m->indices)-(const char *)m;
        fwrite(&d->geometry_offset,4,1,sweep);fwrite(&size,4,1,sweep);fwrite(&d->deferred,8,1,sweep);
        fwrite(d->place,sizeof(Place),1,sweep);count++;
    }
    put(4);put(d->geometry_offset);put(d->mesh->vertices);put(d->mesh->indices);
    fwrite(d->place,sizeof(Place),1,ordered);
    fwrite(&d->deferred,sizeof(d->deferred),1,ordered);
    ++draws;indices+=d->mesh->indices;
}
int reserve_media();
}
int main(int argc,char **argv){
    ordered=fopen(argv[1],"wb");
    sweep=fopen(argv[2],"wb");
    static_assert(sizeof(Place)==72);
    assert(sweep&&ordered&&reserve_media()&&media_init());
    unsigned hidden=0;
    for(int frame=0;frame<628;frame++){
        unsigned world=0;
        float a=frame*.068f;
        float start[]={13059.323f+sinf(frame*.006f)*43,56.4f,4289.59f+frame*.20f};
        float dir[]={cosf(a),-.18f,sinf(a)};
        assert(media_open_world(world,start));
        RwlFrame v{};
        camera_look(&v,start,dir,0);
        memcpy(v.walker,start,12);
        camera_range(&v,world);
        sky_prepare(&v,world,12345,12,0,nullptr);
        float range=fminf(v.far_value,lighting.far_z);
        // The last 128 frames stress selection reuse when the view range
        // grows, shrinks or crosses a cached boundary while moving.
        if(frame>=500)range=20.f+float((frame*13)%113);
        dump=frame<500&&(argc>3||frame%20==9);
        long pos=0;
        if(dump){
            count=0;pos=ftell(sweep);fwrite(&count,4,1,sweep);
            fwrite(start,4,3,sweep);fwrite(v.view,4,16,sweep);fwrite(v.projection,4,16,sweep);fwrite(v.combined,4,16,sweep);
        }
        media_render(start,v.combined,range);
        if(dump){dump=false;fseek(sweep,pos,SEEK_SET);fwrite(&count,4,1,sweep);fseek(sweep,0,SEEK_END);}
        media_render_water();
        put(0);put(region::blocker_count);put(region::covers.count);
        // The actor path asks about different boxes from static scenery.
        // Use a copy so these extra probes do not prewarm screen cells.
        auto copy=region::covers;
        auto saved=checks;
        for(int i=0;i<96;i++){
            float z=1.5f+6.f*(i%17), side=z*(float(i%13)-6)*.16f;
            float x=start[0]+z*dir[0]-side*dir[2],y=start[1]+(i%5)-2,z0=start[2]+z*dir[2]+side*dir[0];
            float lo[]={x-.3f,y,z0-.3f},hi[]={x+.3f,y+2,z0+.3f};
            unsigned h=copy.hidden(lo,hi);hidden+=h;put(h);
        }
        checks=saved;
        if(frame==499)printf("rows %u views %u queued %u mask checks %llu occluder faces %llu total draws %u indices %u\n", region::rows,region::views,region::queued_count,checks,faces,draws,indices);
    }
    printf("Additional actor boxes %u, hidden %u, variable-range frames 128\n",628*96,hidden);
    if(sweep)fclose(sweep);
    return fclose(ordered);
}
"""

def run(tmp,folder,*,test=TEST,trace=None):
    walk=(HERE/'walk_test.cpp').read_text().split('void draw_model(')[0]
    walk='\n'.join(l for l in walk.splitlines() if not l.startswith(('void sound_placed','void volumes_add','void effects_emit')))
    (tmp/'test.cpp').write_text(walk+'\n}\nunsigned long long checks,faces;\n'+test)
    region=(folder/'region.cpp').read_text().replace('namespace region {','namespace region {\nunsigned rows,views,queued_count;')
    region=region.replace('const unsigned k=list.id(row);','const unsigned k=list.id(row);++rows;',1)
    region=region.replace('float distance2=distance(box,eye);','++views;float distance2=distance(box,eye);')
    region=region.replace('pending[queued++]=','++queued_count;pending[queued++]=')
    (tmp/'region.cpp').write_text(region)
    occ=(folder/'occlusion.hpp').read_text().replace('if(masks[k].hides(box))','if((++checks,masks[k].hides(box)))').replace('if(masks[k].hides(region))','if((++checks,masks[k].hides(region)))').replace('Face f;', '++faces;Face f;')
    (tmp/'occlusion.hpp').write_text(occ)
    out=tmp/'records.bin'
    exe=tmp/'test.exe'
    cmd=[TOOLS/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off','-DNOMINMAX','-DWIN32_LEAN_AND_MEAN',
         '-I',HERE,'-I',BASE,'-I',HERE.parent/'input','-I',ROOT/'reverse_engineering/native_prototype/zone_walk_link',
         '-I',ROOT/'include',tmp/'test.cpp',BASE/'media.cpp',BASE/'walk_bridge.cpp',BASE/'sky.cpp','-o',exe]
    subprocess.run(cmd,env=ENV,check=True)
    if trace is not None:
        subprocess.run([exe,out,trace,'all'],env=ENV,cwd=DATA,check=True)
        return out.read_bytes()
    dump=HERE/'runs/14n'/('halas-all.bin' if FULL else 'halas.bin')
    dump.parent.mkdir(exist_ok=True)
    fresh=tmp/dump.name
    subprocess.run([exe,out,fresh]+(['all'] if FULL else []),env=ENV,cwd=DATA,check=True)
    samples=fresh.read_bytes()
    if not dump.exists() and folder==BASE:
        with dump.open('xb') as f:f.write(samples)
    assert dump.read_bytes()==samples, "Different regular draw stream"
    return out.read_bytes()

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp)
        before=run(tmp,BASE)
        after=run(tmp,SRC)
        assert before==after
        print("All ordered model, effect, volume and audio records match.")

