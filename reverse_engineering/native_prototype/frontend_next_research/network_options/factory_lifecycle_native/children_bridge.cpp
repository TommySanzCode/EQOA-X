#include "children.hpp"
#include <cstring>
#include <new>
using namespace eqoa::ntgui_factory;
namespace {
Children children;ChildStorage storage;Object owner{};
uint64_t records[4][128];size_t record_count=0,child_count=0;uint32_t fail_child=0;bool mutate=false;
uint8_t colors[4][23][16];
void put(size_t at,uint32_t x){std::memcpy(owner.data+at,&x,4);}
bool packet(void*,uint32_t entry,Object o){auto& r=records[record_count++];r[0]=1;r[1]=entry;r[2]=o.id;for(uint8_t i=0;i<16;++i)o.data[0xd0+i]=i;return true;}
bool create(void*,const Request& request,uint32_t& child){
    size_t k=record_count++;auto& r=records[k];r[0]=2;r[1]=request.class_id==0x1c7478?0x166958:0x154368;r[2]=request.parent;
    r[3]=owner.id+size_t(request.name.data-owner.data);r[4]=request.count;
    for(size_t i=0;i<request.count;++i){r[5+i*3]=request.properties[i].key;r[6+i*3]=request.properties[i].bits;r[7+i*3]=request.properties[i].indirect_bytes;
        if(request.properties[i].indirect_bytes)std::memcpy(colors[k][i],request.properties[i].indirect,16);}
    ++child_count;child=child_count==fail_child?0:uint32_t(0x3000000+child_count*0x10000);
    if(mutate&&child_count==1&&request.class_id==0x1c7478){put(0x91c,1);put(0x9f8,0x3456789);put(0x9fc,0x87654321);put(0xa0c,7);put(0xa10,9);}
    return true;
}
}
extern "C" __declspec(dllexport) uint32_t execute(uint32_t entry,uint32_t id,uint8_t* data,size_t bytes,uint32_t width,uint32_t height,uint32_t fail,uint32_t change){
    children.~Children();new(&children)Children();ChildServices services{nullptr,packet,create};children.bind(storage,services);owner={id,data,bytes};record_count=child_count=0;fail_child=fail;mutate=bool(change);
    std::memset(records,0,sizeof(records));std::memset(colors,0,sizeof(colors));return uint32_t(children.run(entry,owner,width,height));
}
extern "C" __declspec(dllexport) size_t event_records(void* out,size_t bytes){size_t needed=record_count*sizeof(records[0]);if(bytes<needed)return 0;std::memcpy(out,records,needed);return record_count;}
extern "C" __declspec(dllexport) void event_color(size_t record,size_t property,void* out){std::memcpy(out,colors[record][property],16);}
