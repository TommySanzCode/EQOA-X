#include "properties.hpp"
#include <cstring>
using namespace eqoa::ntgui_button_property;
namespace {
struct Owner {std::uint64_t value=0;Word trace[4096]{},used=0;
 void word(Word v){if(used<4096)trace[used++]=v;}
 static bool parent(void*p,Object live,Object,Object,std::uint64_t&result){auto&o=*static_cast<Owner*>(p);o.word(0);o.word(0x15662c);o.word(live.id);result=o.value;return true;}
 static bool invoke(void*p,Word entry,Word object){auto&o=*static_cast<Owner*>(p);o.word(1);o.word(entry);o.word(object);return true;}
 static bool properties(void*p,Word object,const Property*properties,std::size_t count){auto&o=*static_cast<Owner*>(p);o.word(2);o.word(object);o.word(Word(count));for(std::size_t i=0;i<count;++i){const auto&r=properties[i];o.word(r.key);o.word(Word(r.bits));o.word(Word(r.bits>>32));for(unsigned j=0;j<4;++j){Word v=0;if(r.indirect&&r.indirect_bytes>=16)std::memcpy(&v,r.indirect+j*4,4);o.word(v);}}return true;}
};
}
extern "C" __declspec(dllexport) unsigned button_run(const unsigned char*input,unsigned char*output){
 Word header[3];std::memcpy(header,input,sizeof header);Owner owner;owner.value=std::uint64_t(header[0])|std::uint64_t(header[1])<<32;alignas(16)std::uint8_t images[3][0xa30];std::memcpy(images,input+12,sizeof images);
 static State state;state={};Property seed[64];for(Word i=0;i<64;++i)seed[i]={0xdead0000+i,0xa1b2c3d400000000ull+std::uint64_t(i)*0x12345678,nullptr,0};
 const Services services{&owner,0x15662c,Owner::parent,Owner::invoke,Owner::properties};Result result{0x1122334455667788ull};const CallerStack caller=header[2]?CallerStack{seed,64,~std::uint64_t(0)}:CallerStack{};
 const auto status=notify(state,services,{0x2100000,images[0],0xa30},{0x2200000,images[1],0xa30},{0x2300000,images[2],0xa30},result,caller);
 const Word tail[]={Word(status),state.failed_at,state.pane_count,state.label_count,Word(state.label_known),Word(state.label_known>>32),state.missing_slot,Word(result.value),Word(result.value>>32),owner.used,state.busy?1u:0u,0};
 std::memcpy(output,tail,sizeof tail);std::memcpy(output+sizeof tail,images,sizeof images);std::memcpy(output+sizeof tail+sizeof images,owner.trace,sizeof owner.trace);return Word(status);
}
