// Included after the file, audio and controller stubs of walk_test.cpp.
int reserve_media();
}
#include <cassert>
#include <chrono>
#include <algorithm>
#include <vector>
#include <map>
#include <set>
#include <string>
#include "region.cpp"
#if __has_include("view_budget.hpp")
#include "view_budget.hpp"
#endif
using Key=std::pair<unsigned,unsigned>;
static unsigned io_count,io_bytes;
static unsigned vertices,passes,triangles,terrain,plants,bytes_tex,bytes_geo,depths[8];
static std::set<Key> tex,geo;
static float eye[3],dir[3];
static bool trace;
namespace client {void probe_read(unsigned n){++io_count;io_bytes+=n;}}
extern "C" void draw_model(const Draw *d){
    ++draws;
    const auto& m=*d->mesh;
    const auto& p=*d->place;
    vertices+=m.vertices;
    passes+=m.passes;
    if(d->kind==MEDIA_FLORA)plants++;
    if(!p.kind)terrain+=m.vertices;
    indices+=m.indices;
    unsigned size=16+mesh_stride(&m)*m.vertices+72*m.passes+2*m.indices;
    if(geo.insert({d->kind,d->geometry_offset}).second)bytes_geo+=size;
    float low=1e8f,high=-1e8f;
    if(d->kind==MEDIA_WORLD){
        for(unsigned i=0;i<m.vertices;++i){
            const auto &v=*packed_at(&m,i);
            const float sc=p.scale>0?p.scale:1;
            float x=v.p[0],y=v.p[1],z=v.p[2];
            if(p.kind){
                x=p.pos[0]+sc*(cosf(p.yaw)*v.p[0]+sinf(p.yaw)*v.p[2]);
                y=p.pos[1]+sc*v.p[1];
                z=p.pos[2]+sc*(cosf(p.yaw)*v.p[2]-sinf(p.yaw)*v.p[0]);
            }
            float depth=(x-eye[0])*dir[0]+(y-eye[1])*dir[1]+(z-eye[2])*dir[2];
            low=fminf(low,depth);high=fmaxf(high,depth);
            ++depths[depth<0?0:depth<32?1:depth<64?2:depth<96?3:depth<128?4:depth<180?5:depth<250?6:7];
        }
    }
    for(unsigned i=0;i<m.passes;++i){
        const Surface &s=surfaces(&m)[i];
        if(tex.insert({d->kind,s.offset}).second)bytes_tex+=s.bytes;
        triangles+=s.indices/3;
    }
    if(trace&&d->kind==MEDIA_WORLD)
        fprintf(stderr,"%u,%x,%u,%u,%u,%u,%u,%u,%d,%d,%d,%d,%d\n",d->geometry_offset,p.id,p.kind,m.vertices,m.indices/3,m.passes,size,p.bytes,p.room,int(low),int(high),int(p.pos[0]),int(p.pos[2]));
}
int main(int argc,char **argv){
    assert(argc>=3&&reserve_media()&&media_init());
    auto input=fopen(argv[1],"r"),out=fopen(argv[2],"w");
    assert(input&&out);
    fprintf(out,"tag,world,x,y,z,yaw,pitch,cap,step,room,flags,native,near,far,calls,verts,terrain,plants,tris,passes,geo,tex,geo_kib,tex_kib,reads,read_kib,behind,z32,z64,z96,z128,z180,z250,beyond\n");
    char name[100];unsigned world,t=0;
    float yaw,pitch,limit;int repeat;
    while(fscanf(input,"%99s %u %f %f %f %f %f %f %d",name,&world,eye,eye+1,eye+2,&yaw,&pitch,&limit,&repeat)==9){
        if(!media_open_world(world,eye)){fprintf(stderr,"unsupported %s %u %f %f %f\n",name,world,eye[0],eye[1],eye[2]);continue;}
        for(int k=0;k<repeat;k++){
            float forward[]={cosf(yaw),pitch,sinf(yaw)};
            RwlFrame v{};camera_look(&v,eye,forward,0);
            memcpy(v.walker,eye,12);
            camera_range(&v,world);
            memcpy(dir,v.camera_direction,sizeof dir);
            t+=33;
            sky_prepare(&v,world,t,20.f,0,nullptr);
            float native=fminf(v.far_value,lighting.far_z);
            float range=native;
#if __has_include("view_budget.hpp")
            view_budget::Range budget{};
#ifdef TEST_ENTRY_COST
            if(limit<0)budget.prime(media_entry_cost(eye,v.combined,native),native);
            else
#endif
            budget.cap=limit;
            lighting.clip_z=budget.apply(v.far_value,lighting.near_z,lighting.far_z,lighting.submerged!=0);
#else
            if(limit>0)range=fminf(limit,native);
#endif
            draws=indices=triangles=vertices=passes=terrain=plants=bytes_geo=bytes_tex=io_count=io_bytes=0;
            memset(depths,0,sizeof depths);geo.clear();tex.clear();
            trace=argc>=4&&k==repeat-1&&!strcmp(name,argv[3]);
            media_render(eye,v.combined,range);
            media_flora(eye,v.combined);
            media_render_water();
            unsigned flags=0;int room=media_room(eye,nullptr,&flags);
            fprintf(out,"%s,%u,%.3f,%.3f,%.3f,%.4f,%.3f,%.1f,%d,%d,%u,%.1f,%.1f,%.1f,%u,%u,%u,%u,%u,%u,%zu,%zu,%u,%u,%u,%u",
                name,world,eye[0],eye[1],eye[2],yaw,pitch,limit,k,room,flags,native,lighting.near_z,fminf(range,lighting.far_z),draws,vertices,terrain,plants,triangles,passes,geo.size(),tex.size(),bytes_geo/1024,bytes_tex/1024,io_count,io_bytes/1024);
            for(auto n:depths)fprintf(out,",%u",n);
            fputc('\n',out);
        }
    }
    fclose(input);return fclose(out);
}
