#include "transaction.hpp"
#include <array>
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_property_transaction;
constexpr Word LIVE=0x2100000,CLASS=0x2400000,HEAP=0x2600000,PROPERTIES=0x2500000;
struct Input {Word header[8];std::uint8_t live[0x1000],classes[0x400],heap[0x3000];};
struct Output {Word header[8],events[8][6];std::uint8_t live[0x1000],classes[0x400],heap[0x3000];};
static_assert(sizeof(Output)==17632);
static Word read(const std::uint8_t* p,unsigned at){Word value;std::memcpy(&value,p+at,4);return value;}
static void put(std::uint8_t* p,unsigned at,Word value){std::memcpy(p+at,&value,4);}
struct Context {
    const Input& input;Output& output;unsigned calls=0;
    bool event(Word entry,Word a=0,Word b=0,Word c=0,Word d=0,Word e=0){if(calls>=8)return false;Word row[]={entry,a,b,c,d,e};std::memcpy(output.events[calls++],row,sizeof(row));return !input.header[2]||calls!=input.header[2];}
    Services services(){return {this,
        [](void* p,Id cls,Word slot,Word& value){auto& c=*static_cast<Context*>(p);if(cls<CLASS||cls-CLASS>0x200||slot>0x1fc)return false;value=read(c.output.classes,cls-CLASS+slot);return true;},
        [](void* p,Word size,Object& object){auto& c=*static_cast<Context*>(p);const Word id=c.input.header[3]?0:HEAP;if(!c.event(0x11b6f0,size,id))return false;object={id,id?c.output.heap:nullptr,id?size:0};if(c.input.header[1]==1)put(c.output.live,0x4c,CLASS+0x200);return true;},
        [](void* p,Word message){return static_cast<Context*>(p)->event(0x1acc20,message);},
        [](void* p,Id cls,Object desired,const Property* property,std::size_t count){auto& c=*static_cast<Context*>(p);if(!c.event(0x14b6d0,cls,desired.id,PROPERTIES,static_cast<Word>(count)))return false;std::memcpy(desired.data+0x50,&property[0].bits,8);if(c.input.header[1]==2)put(c.output.live,0x4c,CLASS+0x200);return true;},
        [](void* p,Id method,Object live,Object desired,Object previous,const Property*,std::size_t count,std::uint64_t& value){auto& c=*static_cast<Context*>(p);if(!c.event(method,live.id,desired.id,previous.id,PROPERTIES,static_cast<Word>(count)))return false;if(c.input.header[1]==3){const std::uint64_t change=0xa1a2a3a4a5a6a7a8ull;for(auto object:{live,desired,previous})std::memcpy(object.data+0x58,&change,8);}value=std::uint64_t(c.input.header[4])|std::uint64_t(c.input.header[5])<<32;return true;},
        [](void* p,Object allocation){auto& c=*static_cast<Context*>(p);if(!c.event(0x11b728,allocation.id))return false;if(c.input.header[1]==4){const std::uint64_t change=0xb1b2b3b4b5b6b7b8ull;std::memcpy(c.output.live+0x60,&change,8);}return true;}};}
};
int main(int argc,char** argv){if(argc!=3)return 2;auto* input=std::fopen(argv[1],"rb");auto* output=std::fopen(argv[2],"wb");if(!input||!output)return 3;static Input in;static Output out;
    while(std::fread(&in,sizeof(in),1,input)==1){std::memset(&out,0,sizeof(out));std::memcpy(out.live,in.live,sizeof(in.live));std::memcpy(out.classes,in.classes,sizeof(in.classes));std::memcpy(out.heap,in.heap,sizeof(in.heap));Context context{in,out};auto services=context.services();State state;Result result{0x1122334455667788ull};Property property{0x39,std::uint64_t(in.header[6])|std::uint64_t(in.header[7])<<32,nullptr,0};
        const auto status=update(state,services,{LIVE,out.live,sizeof(out.live)},&property,1,result);Word header[]={static_cast<Word>(status),state.failed_at,static_cast<Word>(state.allocation_live),static_cast<Word>(state.release_attempted),context.calls,static_cast<Word>(result.value),static_cast<Word>(result.value>>32),0};std::memcpy(out.header,header,sizeof(header));if(std::fwrite(&out,sizeof(out),1,output)!=1)return 4;
    }
    const bool error=std::ferror(input)||std::ferror(output);std::fclose(input);if(std::fclose(output))return 5;return error?6:0;
}
