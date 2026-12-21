// Compare actual ground-cover draws, including textures, pose, ordering and opacity.
#include "media.h"
#include "mesh_stream.hpp"
#include "frustum.hpp"
#include "projection.hpp"
#include <cassert>
#include <cstdio>
#include <cmath>
#include <cstdint>
#include <vector>
namespace client {
struct File {
    FILE *f;
    unsigned bytes,reads,failed;
    bool fail;
    void open(const char *path,bool faults=false){
        if(f)fclose(f);
        f=fopen(path,"rb");assert(f);
        fseek(f,0,SEEK_END);bytes=ftell(f);rewind(f);
        reads=failed=0;fail=faults;
    }
    bool read(unsigned at,void *dst,unsigned n){
        if(++reads%13==0 && fail){++failed;return false;}
        return !fseek(f,at,SEEK_SET)&&fread(dst,1,n,f)==n;
    }
};
}
#include "compare.inc"
static unsigned views,peak;
static void camera(const float eye[3],int t){
    namespace pj=eqoa_room_walk_projection;
    pj::Matrix v{},p{},m{};
    assert(pj::init_projection(p,55.f,1.4285715f,.1f,900));
    const float c=cosf(t*.23561945f),s=sinf(t*.23561945f),pitch=.44f*sinf(.11f*t);
    const float a=cosf(pitch),b=sinf(pitch);
    const float axes[3][3]={{c,0,-s},{-b*s,a,-b*c},{a*s,b,a*c}};
    for(int i=0;i<3;i++){
        float offset=0;
        for(int j=0;j<3;j++){
            v.setf(4*j+i,axes[i][j]);offset-=axes[i][j]*eye[j];
        }
        v.setf(12+i,offset);
    }
    v.setf(15,1);
    pj::multiply(m,v,p);
    float combined[16]={};
    if(t>=0)memcpy(combined,m.words,64);
    prior::frame.clear();now::frame.clear();
    prior::media_flora(eye,combined);now::media_flora(eye,combined);
    assert(prior::frame==now::frame&&prior::draws==now::draws);
    assert(prior::top==now::top&&prior::turn==now::turn);
    assert(prior::geometry[MEDIA_FLORA].reads==now::geometry[MEDIA_FLORA].reads);
    assert(prior::ground.reads==now::ground.reads);
    assert(prior::grass.used==now::grass.used);
    if(now::grass.used>peak)peak=now::grass.used;
    for(unsigned i=0;i<now::grass.used;i++){
        auto &x=now::grass.visible[i];auto &y=prior::grass.visible[i];
        assert(x.distance2==y.distance2&&!memcmp(x.p,y.p,sizeof *x.p));
    }
    views++;
}
static void summary(const char *label){
    printf("%s: %u views, %u matching draws, matrix evaluations %u -> %u, mesh lookups %u -> %u\n",
           label,views,now::draws,prior::matrices,now::matrices,prior::lookups,now::lookups);
    assert(now::draws && prior::matrices>now::matrices && prior::lookups>now::lookups);
    views=prior::draws=now::draws=prior::matrices=now::matrices=prior::lookups=now::lookups=0;
}
int main(int argc,char **argv){
    assert(argc==2);
    constexpr unsigned large=4*1024*1024;
    printf("Grid delta %lld bytes\n",(long long)sizeof(now::grass)-(long long)sizeof(prior::grass));
    for(int stress=0;stress<2;stress++){
        unsigned size=stress?1024:large;
        prior::begin(0,size,stress);now::begin(0,size,stress);
        for(unsigned i=0;i<96;i++){
            const float eye[]={13046.39f+i*.42f,56.f,4300.55f+1.5f*sinf(i*.125f)};
            camera(eye,i);
        }
        if(stress){
            printf("Small ring wraps %u, injected failed reads %u\n",now::turn-1,now::geometry[MEDIA_FLORA].failed);
            assert(now::turn>1&&now::geometry[MEDIA_FLORA].failed);
        }
        summary(stress?"Halas fault test":"Halas turns");
    }
    for(unsigned world=0;world<6;world++){
        prior::begin(world,large,false);now::begin(world,large,false);
        char path[1024];
        snprintf(path,sizeof path,"%s/check%u.bin",argv[1],world);
        FILE *samples=fopen(path,"rb");assert(samples);
        unsigned row[3];
        while(fread(row,sizeof row,1,samples)==1){
            assert(row[2]);
            unsigned sample[2];float reference[12];
            assert(fread(sample,sizeof sample,1,samples)==1&&fread(reference,sizeof reference,1,samples)==1);
            assert(!fseek(samples,(row[2]-1)*56,SEEK_CUR));
            const float eye[]={row[0]*40.f+20,reference[10],row[1]*40.f+20};
            camera(eye,-1);
            for(int j=0;j<12;j++)camera(eye,2*j);
        }
        fclose(samples);
    }
    printf("Peak retained group %u\n",peak);assert(peak==700);
    summary("Six-world field sweeps");
}
