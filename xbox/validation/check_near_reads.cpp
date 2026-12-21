// Exercise the bounded lookahead independently of draw or disk timings.
#include "mesh_stream.hpp"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <random>

struct Item {
    struct Model {
        unsigned at,bytes;
        bool resident;
        bool cached()const{return resident;}
    } model;
    bool visible;
};
bool visible(const Item &p){return p.visible;}
static unsigned extent(const Item *items,unsigned n){
    using namespace mesh_stream;
    uint64_t first=items->model.at,last=first+items->model.bytes;
    uint64_t actual=items->model.bytes;
    if(!actual||last>UINT32_MAX||actual>=capacity)return 1;
    unsigned i=1;
    for(;i<n;i++){
        const Item &p=items[i];
        if(!p.visible||p.model.cached()||!p.model.bytes)break;
        uint64_t a=p.model.at,end=a+p.model.bytes;
        if(a<last||a-last>nearby||end>UINT32_MAX||end-first>capacity)break;
        actual+=p.model.bytes;
        if((end-first)*3>actual*4)break;
        last=end;
    }
    return i;
}
int main(){
    using namespace mesh_stream;
    static_assert(capacity==65536&&nearby==8192);
    static Window w;
    static unsigned char out[capacity];
    auto get=[](unsigned at,void *dest,unsigned n){
        for(unsigned i=0;i<n;i++)static_cast<unsigned char*>(dest)[i]=(at+i)%239;
        return true;
    };
    auto fail=[](unsigned,void *dest,unsigned n){std::memset(dest,0x7a,n);return false;};
    assert(w.fill(300,20000,get));
    assert(!w.take(301,out,1,nearby)&&!w.take(300,out,12,nearby));
    assert(w.fill(300,20000,get)&&w.take(300,out,8,nearby));
    assert(!w.take(308+nearby+1,out,1,nearby));
    assert(w.fill(300,20000,get)&&w.take(300,out,8,nearby));
    assert(!w.take(307,out,1,nearby)&&!w.take(308,out,1,nearby));
    assert(w.fill(300,20000,get)&&w.take(300,out,8,nearby));
    assert(!w.fill(400,300,fail)&&!w.take(308,out,1,nearby));
    assert(w.fill(0xffff0000u,65535,get));
    assert(w.take(0xffff0000u,out,65534,nearby));
    assert(!w.take(0xffffffffu,out,4,nearby));
    Item cases[]={{{0,12288,false},true},{{20480,12288,false},true},{{32768,32768,false},true}};
    assert(limit(cases,cases+3,visible,nearby)==cases+3);
    cases[1].model.bytes--;
    assert(limit(cases,cases+3,visible,nearby)==cases+1);
    cases[1].model.bytes++;
    cases[1].model.at++;
    assert(limit(cases,cases+3,visible,nearby)==cases+1);
    cases[1].model.at--;
    cases[1].visible=false;
    assert(limit(cases,cases+3,visible,nearby)==cases+1);
    cases[1].visible=true;cases[1].model.resident=true;
    assert(limit(cases,cases+3,visible,nearby)==cases+1);
    std::mt19937 rnd(0x125667u);
    Item list[64];
    unsigned grouped=0,sampled=0;
    for(unsigned test=0;test<100000;test++){
        unsigned n=2+rnd()%62;
        unsigned start=rnd();if(test%5==0)start=~0u-rnd()%100000;
        unsigned at=start;
        for(unsigned i=0;i<n;i++){
            if(i){
                unsigned r=rnd()%12;
                if(r<6)at+=rnd()%(r?3500:12000);
                if(r==6)at-=rnd()%100;
                if(r==7)at=rnd();
            }
            unsigned len=rnd()%(test%19?16384:100000);
            list[i]={{at,len,i!=0&&rnd()%23==0},!i||rnd()%29!=0};
            at+=len;
        }
        unsigned stop=extent(list,n);
        assert(limit(list,list+n,visible,nearby)==list+stop);
        if(stop==1)continue;
        grouped++;
        if(test%19!=1)continue;
        const auto &final=list[stop-1].model;
        unsigned length=final.at+final.bytes-start;
        assert(w.fill(start,length,get));
        for(unsigned j=0;j<stop;j++){
            auto &m=list[j].model;
            assert(w.take(m.at,out,m.bytes,nearby));
            for(unsigned k=0;k<m.bytes;k++)assert(out[k]==(m.at+k)%239);
            sampled++;
        }
        assert(!w.remaining&&!w.take(start,out,1,nearby));
    }
    assert(grouped>20000&&sampled>1000);
    printf("100000 independent plans, %u grouped, %u deliveries verified.\n",grouped,sampled);
}
