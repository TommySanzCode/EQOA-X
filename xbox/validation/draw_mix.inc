// Characterize the submission stream without changing the renderer.
// Count exact neighbours and conservative outside boxes separately from
// optimistic estimates such as triangle facing and material sorting.
#include <cassert>
#include <vector>
#include <set>
#include <map>
#include "surface_order.h"
#include <array>
#include "frustum.hpp"
namespace mix {
struct Point { float x[3]; float clip[3]; };
using Key=std::array<unsigned,8>;
Key prior;
std::set<Key> textures;
frustum::View view;
struct Totals {
    unsigned models,passes,verts,triangles,alpha,blend,adjacent,offscreen,off_triangles;
    unsigned back,back_triangles,loose,opaque,terrain,small,consecutive_opaque;
    unsigned groupable,pair,unique,section_offscreen;
} totals;
struct Routing {
    TileOrder touched{};
    std::map<Key,unsigned> seen;
    unsigned group=0,draws=0,joins=0;
    void reset(){draws=group=0;touched={};seen.clear();}
    void add(Key k,TileRange box){
        if(draws==128)reset();
        unsigned &i=seen[k];
        if(i&&i>=latest_group(&touched,box))joins++;
        else i=++group;
        occupy_tiles(&touched,box,i);
        draws++;
    }
} complete,per_pass;
static std::vector<Point> world_vertices;
void submit(const Draw &d){
    if(d.kind!=MEDIA_WORLD)return;
    auto &tot=totals;
    const auto &m=*d.mesh;
    const auto &o=*d.place;
    tot.models++;tot.verts+=m.vertices;
    const float scale=o.scale>0?o.scale:1.f;
    const float c=cosf(o.yaw)*scale,s=sinf(o.yaw)*scale;
    const auto t=view.matrix;
    float all_hi[3]={-1e12f,-1e12f,-1e12f},all_lo[3]={1e12f,1e12f,1e12f};
    world_vertices.resize(m.vertices);
    for(unsigned i=0;i<m.vertices;i++){
        auto &p=world_vertices[i];
        auto a=packed_at(&m,i)->p;
        if(o.kind){
            p.x[0]=a[0]*c+a[2]*s+o.pos[0];p.x[1]=a[1]*scale+o.pos[1];p.x[2]=-a[0]*s+a[2]*c+o.pos[2];
        }else memcpy(p.x,a,12);
        for(unsigned q=0;q<3;q++){all_hi[q]=fmaxf(all_hi[q],p.x[q]);all_lo[q]=fminf(all_lo[q],p.x[q]);}
        for(unsigned j=0;j<3;j++){
            unsigned k=j==2?3:j;
            p.clip[j]=p.x[0]*t[k]+p.x[1]*t[k+4]+p.x[2]*t[k+8]+t[k+12];
        }
    }
    auto bounds=projected_range(t,all_lo,all_hi);
    const auto ix=mesh_indices(&m);
    bool any=false;
    for(unsigned i=0;i<m.passes;i++){
        auto &pass=surfaces(&m)[i];
        if(!pass.indices||(pass.lod!=255&&pass.lod!=d.lod))continue;
        unsigned triangles=pass.indices/3;
        tot.triangles+=triangles;
        tot.alpha+=!!pass.alpha;tot.blend+=!!pass.blend;
        tot.terrain+=!o.kind;tot.small+=triangles<=8;tot.opaque+=!pass.blend;
        Key key{};
        static_assert(offsetof(Surface,uv)==40);
        memcpy(key.data(),(const char*)&pass+8,32);
        key[5]=0; // omit layer, lod, material, flags
        if(tot.passes&&key==prior){
            tot.adjacent++;
            if(!pass.blend)tot.consecutive_opaque++;
        }
        tot.passes++;
        if(!pass.blend){
            if(!textures.insert(key).second)tot.groupable++;
        }
        prior=key;
        float hi[3]={-1e12f,-1e12f,-1e12f},lo[3]={1e12f,1e12f,1e12f};
        bool face=false;
        for(unsigned k=pass.first;k<pass.first+pass.indices;k+=3){
            for(unsigned j=0;j<3;j++){
                assert(ix[k+j]<m.vertices);
                const float *v=world_vertices[ix[k+j]].x;
                for(unsigned q=0;q<3;q++){
                    hi[q]=fmaxf(hi[q],v[q]);lo[q]=fminf(lo[q],v[q]);
                }
            }
            auto a=world_vertices[ix[k]].clip,b=world_vertices[ix[k+1]].clip,z=world_vertices[ix[k+2]].clip;
            if(a[2]<.15f||b[2]<.15f||z[2]<.15f)face=true;
            else{
                float x=a[0]/a[2],y=a[1]/a[2];
                float signed_area=(b[0]/b[2]-x)*(z[1]/z[2]-y)-(z[0]/z[2]-x)*(b[1]/b[2]-y);
                if(signed_area>=0)face=true;
            }
        }
        complete.add(key,bounds);per_pass.add(key,projected_range(t,lo,hi));
        if(!view.box(lo,hi,.25f)){
            tot.offscreen++;tot.off_triangles+=triangles;
        }else if(!face){tot.back++;tot.back_triangles+=triangles;}
        else any=true;
    }
    tot.loose+=!any;
}
int check(const char *path){
    FILE *in=fopen(path,"rb");
    assert(in);
    unsigned char raw[22808];
    unsigned j=0;
    while(fread(raw,sizeof raw,1,in)){
        unsigned w;
        float range;
        RwlFrame v{};
        static_assert(offsetof(RwlFrame,portrait)==300);
        memcpy(&w,raw+16,4);memcpy(&v,raw+24,304);memcpy(&range,raw+476,4);
        assert(v.near_value==.1f&&w<6&&v.supported);
        assert(media_open_world(w,v.walker));
        camera_range(&v,w);
        view.set(v.combined,frustum::field_y);
        prior={};textures.clear();totals={};
        complete.reset();per_pass.reset();complete.joins=per_pass.joins=0;
        // The second submission includes resident occlusion tests.
        media_render(v.camera_origin,v.combined,fminf(range,v.far_value));
        prior={};textures.clear();totals={};
        complete.reset();per_pass.reset();complete.joins=per_pass.joins=0;
        media_render(v.camera_origin,v.combined,fminf(range,v.far_value));
        const auto &a=totals;
        printf("%u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u\n",j++,a.models,a.passes,a.verts,
               a.triangles,a.alpha,a.blend,a.adjacent,a.offscreen,a.off_triangles,a.back,a.back_triangles,
               a.loose,a.terrain,a.small,a.consecutive_opaque,a.groupable,a.opaque,complete.joins,per_pass.joins);
    }
    return ferror(in)||fclose(in);
}
}
