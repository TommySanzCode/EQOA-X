// Read actual Xbox streams. Compare retail VI world matrices and sprite bytes.
#include "flora.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <cstdlib>
struct File {
    FILE *f;
    unsigned bytes,reads;
    File(const char *name){ f=fopen(name,"rb");assert(f);fseek(f,0,SEEK_END);bytes=ftell(f);rewind(f);reads=0;}
    bool read(unsigned at,void *dst,unsigned n){++reads;return !fseek(f,at,SEEK_SET)&&fread(dst,1,n,f)==n;}
    ~File(){fclose(f);}
};
static flora::Grid grid;
int main(){
    unsigned total=0,peak=0;
    printf("grid %zu bytes\n",sizeof grid);
    assert(flora::opacity(100)==255&&flora::opacity(1600)==0&&flora::opacity(625)==128);
    for(unsigned id=0;id<6;++id){
        char path[48];
        sprintf(path,"g%u.flr",id);File flr(path);assert(grid.load(flr));
        sprintf(path,"g%u.geo",id);File geo(path);
        sprintf(path,"check%u.bin",id);File expected(path);
        unsigned h[3],n=0,diff=0;
        float delta=0,angle=0;
        while(fread(h,1,12,expected.f)==12){
            unsigned x=h[0],z=h[1],count=h[2];
            assert(grid.update(flr,x,z));
            const auto &s=grid.cells[z%3][x%3];
            assert(s.size==count&&s.x==int(x)&&s.z==int(z));
            const auto before=flr.reads;
            assert(grid.update(flr,x,z)&&before==flr.reads);
            for(unsigned j=0;j<count;j++){
                const auto &p=s.plants[j];
                assert(p.model<grid.h.models);
                auto &m=grid.models[p.model];
                unsigned b[2];float ref[12],actual[16];
                assert(fread(b,1,8,expected.f)==8&&fread(ref,1,48,expected.f)==48);
                char a[4096],c[4096];
                assert(m.bytes<sizeof a&&b[1]<sizeof c);
                if(b[1]!=m.bytes||!geo.read(b[0],a,b[1])||!geo.read(m.at,c,m.bytes)||memcmp(a,c,m.bytes))diff++;
                p.matrix(actual);
                for(int i=0;i<12;++i){
                    float err=fabsf(ref[i]-actual[i/3*4+i%3]);
                    if(i>=9)delta=fmaxf(delta,err);else angle=fmaxf(angle,err);
                }
                n++;
            }
            const float eye[]={x*40.f+20,s.plants[0].pos[1],z*40.f+20};
            frustum::View view{};
            grid.gather(x,z,eye,view);assert(grid.used<=700);
            if(grid.used>peak)peak=grid.used;
            for(unsigned i=1;i<grid.used;++i)assert(grid.visible[i].distance2<=grid.visible[i-1].distance2);
            assert(grid.update(flr,x+1,z)&&grid.update(flr,x,z+1)&&grid.update(flr,x,z));
        }
        printf("world %u sampled %u model differences %u max XYZ delta %.6f max basis delta %.6f\n",id,n,diff,delta,angle);
        fflush(stdout);
        total+=n;
        assert(n&&diff==0&&delta<.02f&&angle<.001f);
    }
    printf("%u placements, peak %u\n",total,peak);
    assert(peak==700);
}
