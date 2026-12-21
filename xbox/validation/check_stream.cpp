// Invalid ranges, exact boundary, interrupted transfers and a deterministic
// randomized reference. Standalone desktop test for mesh_stream.hpp.
#include "mesh_stream.hpp"
#include <cassert>
#include <cstdio>
#include <random>
struct Item {
    struct Model{
        unsigned at,bytes;
        bool resident;
        bool cached()const{return resident;}
    } model;
    bool visible;
};
bool accept(const Item &p){return p.visible;}
int main(){
    using namespace mesh_stream;
    Window w{};
    unsigned char dest[capacity]={};
    auto reader=[](unsigned at,void *v,unsigned n){
        for(unsigned i=0;i<n;i++)static_cast<unsigned char*>(v)[i]=(at+i)%251;
        return true;
    };
    auto fail=[](unsigned,void*,unsigned){return false;};
    assert(!w.take(0,dest,1)&&!w.fill(3,0,reader)&&!w.fill(0,capacity+1,reader));
    assert(!w.fill(~0u-2,4,reader)&&w.fill(100,capacity,reader));
    assert(w.take(100,dest,41)&&w.take(141,dest+41,capacity-41));
    for(unsigned i=0;i<capacity;i++)assert(dest[i]==(100+i)%251);
    assert(!w.take(100,dest,2)&&w.fill(20,23,reader));
    assert(!w.take(19,dest,1)&&!w.take(20,dest,1));
    assert(w.fill(50,15,reader)&&!w.fill(0,1,fail)&&!w.take(50,dest,15));
    assert(w.fill(0,12,reader)&&!w.take(0,dest,13)&&!w.take(0,dest,1));
    assert(w.fill(1,15,reader));
    w.reset();assert(!w.take(1,dest,15));

    constexpr unsigned half=capacity/2;
    Item test[]={{{0,half,false},true},{{half,half,false},true},{{capacity,4,false},true}};
    assert(limit(test,test+3,accept)==test+2);
    test[1].model.resident=true;assert(limit(test,test+3,accept)==test+1);
    test[1].model.resident=false;test[1].visible=false;assert(limit(test,test+3,accept)==test+1);
    test[1].visible=true;test[1].model.at++;assert(limit(test,test+3,accept)==test+1);
    std::mt19937 gen(0x50190);
    Item list[128];
    for(unsigned it=0;it<50000;it++){
        unsigned n=1+gen()%128,start=it%2?gen():(~0u-unsigned(gen()%65536)),at=start;
        for(unsigned i=0;i<n;i++){
            if(i&&!(gen()%9))at=gen();
            unsigned length=gen()%5400;
            list[i]={{at,length,i>0&&gen()%13==0},!i||gen()%21!=0};
            at+=length;
        }
        unsigned end=1;
        unsigned long long next=(unsigned long long)start+list[0].model.bytes;
        if(list[0].model.bytes)for(;end<n;end++){
            auto &m=list[end];
            if(!m.visible||m.model.resident||next!=m.model.at||!m.model.bytes)break;
            next+=m.model.bytes;
            if(next>0xffffffffu||next-start>capacity)break;
        }
        assert(limit(list,list+n,accept)==list+end);
    }
    puts("Verified 50000 groups plus bounds, cache, failed transfer and reset cases.");
}
