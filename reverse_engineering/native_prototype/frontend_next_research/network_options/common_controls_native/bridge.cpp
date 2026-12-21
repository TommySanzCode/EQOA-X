#include "controls.hpp"
#include <cstddef>
#include <cstring>
using namespace eqoa::ntgui_common_controls;
namespace {
struct Owner {Word globals[4]{},calls=0,mutation_at=0,replacement[4]{};Word*output=nullptr;
 static bool record(Owner&o,Word op,Word object,Value value){if(o.calls==32)return false;Word row[]={op,object,Word(value),Word(value>>32)};std::memcpy(o.output+4+o.calls*4,row,sizeof row);++o.calls;if(o.calls==o.mutation_at)std::memcpy(o.globals,o.replacement,sizeof o.globals);return true;}
 static bool property(void*p,Word object,Value value){return record(*static_cast<Owner*>(p),0,object,value);}
 static bool opacity(void*p,Word object,Value value){return record(*static_cast<Owner*>(p),1,object,value);}
};
}
extern "C" unsigned common_run(const Word*input,Word*output){
 Owner o;std::memcpy(o.globals,input+6,16);o.mutation_at=input[10];std::memcpy(o.replacement,input+11,16);o.output=output;std::memset(output,0,136*4);
 State state;const Services services{&o,Owner::property,Owner::opacity};const auto status=input[0]?hide(state,services,o.globals):set(state,services,o.globals,input[1],Value(input[2])|Value(input[3])<<32,Value(input[4])|Value(input[5])<<32);
 output[0]=Word(status);output[1]=state.failed_entry;output[2]=state.completed_calls;output[3]=o.calls;std::memcpy(output+132,o.globals,16);return Word(status);
}
