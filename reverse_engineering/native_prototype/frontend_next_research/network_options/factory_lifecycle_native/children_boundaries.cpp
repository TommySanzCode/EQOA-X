#include "children.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
using namespace eqoa::ntgui_factory;
namespace {
size_t cases=0,checks=0;
void check(bool ok){++checks;if(!ok){std::fprintf(stderr,"child check %zu failed\n",checks);std::exit(1);}}
struct Test {
    Children owner;ChildStorage storage;ChildServices services;
    uint8_t images[10][2608];Object object;size_t calls=0,packets=0;int mode=0;
    static bool packet(void* p,uint32_t,Object o){auto& t=*static_cast<Test*>(p);++t.packets;
        if(t.mode==1)return false;
        if(t.mode==2)t.owner.run(0x14d3a4,o,640,448);
        return true;
    }
    static bool create(void* p,const Request&,uint32_t& out){auto& t=*static_cast<Test*>(p);++t.calls;out=0x4000000+uint32_t(t.calls)*0x10000;
        if(t.mode==3)return false;
        if(t.mode==4)t.owner.run(0x14d3a4,t.object,640,448);
        if(t.mode==5||t.mode==6){size_t i=t.storage.depth;Object nested{uint32_t(0x5000000+i*0x10000),t.images[i],sizeof(t.images[i])};
            uint32_t entry=t.mode==5?0x14d3a4:0x161dbc;t.owner.run(entry,nested,640,448);
        }
        return true;
    }
    void reset(int m=0){owner.~Children();new(&owner)Children();calls=packets=0;mode=m;
        for(auto& image:images){std::memset(image,0,sizeof(image));std::memcpy(image+0x58,"name",4);}
        object={0x3000000,images[0],sizeof(images[0])};services={this,packet,create};check(owner.bind(storage,services)==Fault::Ok);++cases;
    }
    void reject(uint32_t entry,Fault fault){uint8_t before[2608];std::memcpy(before,images[0],sizeof(before));check(owner.run(entry,object,640,448)==fault);check(storage.depth==0);check(std::memcmp(before,images[0],sizeof(before))==0);check(!calls&&!packets);}
} t;
uint32_t get(size_t at){uint32_t x;std::memcpy(&x,t.images[0]+at,4);return x;}
}
int main(){
    t.reset();t.reject(0,Fault::InvalidOwnedInput);
    t.reset();t.object.bytes=0xa2f;t.reject(0x161dbc,Fault::InvalidOwnedInput);
    t.reset();t.object.id=0xfffffff0;t.reject(0x161dbc,Fault::InvalidOwnedInput);
    t.reset();t.object.data=nullptr;t.reject(0x161dbc,Fault::InvalidOwnedInput);
    t.reset();std::memset(t.images[0]+0x58,'x',64);t.reject(0x161dbc,Fault::InvalidOwnedInput);
    t.reset();t.object.data=reinterpret_cast<uint8_t*>(&t.storage);t.reject(0x161dbc,Fault::InvalidOwnedInput);
    t.reset();t.object.data=reinterpret_cast<uint8_t*>(&t.owner);t.reject(0x161dbc,Fault::InvalidOwnedInput);
    t.reset(1);check(t.owner.run(0x14d3a4,t.object,640,448)==Fault::ServiceFailure);check(t.packets==1&&t.calls==0);check(get(0xa4)==1&&get(0x50c)==255&&get(0x98)==0);check(t.storage.depth==0);check(t.owner.run(0x161dbc,t.object,640,448)==Fault::ServiceFailure);check(t.packets==1&&t.calls==0);
    t.reset(2);check(t.owner.run(0x14d3a4,t.object,640,448)==Fault::Reentrant);check(t.packets==1&&get(0x98)==0);check(t.storage.depth==0);
    t.reset(3);check(t.owner.run(0x161dbc,t.object,640,448)==Fault::ServiceFailure);check(t.calls==1);check(get(0x4d0)==2&&get(0x910)==0&&get(0x914)==0);check(t.storage.depth==0);
    t.reset(4);check(t.owner.run(0x161dbc,t.object,640,448)==Fault::InvalidOwnedInput);check(t.calls==1);check(get(0x910)==0&&get(0x914)==0);check(t.storage.depth==0);
    t.reset(5);check(t.owner.run(0x161dbc,t.object,640,448)==Fault::Ok);check(t.calls==2&&t.packets==2);check(get(0x910)==0x4010000&&get(0x914)==0x4020000);check(t.storage.depth==0);
    t.reset(6);check(t.owner.run(0x161dbc,t.object,640,448)==Fault::DepthLimit);check(t.calls==8&&t.packets==0);check(get(0x910)==0&&get(0x914)==0);check(t.storage.depth==0);
    t.reset();check(t.owner.bind(t.storage,t.services)==Fault::AlreadyBound);check(t.owner.run(0x161dbc,t.object,640,448)==Fault::AlreadyBound);check(!t.calls);
    std::printf("{\"status\":\"passed\",\"cases\":%zu,\"checks\":%zu}\n",cases,checks);
}
