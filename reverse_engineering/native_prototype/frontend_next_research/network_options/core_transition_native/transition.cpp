#include "transition.hpp"
#include <cstring>
namespace eqoa::ntgui_core_transition {namespace {
template<class T>T get(Object o,std::size_t at){T v;std::memcpy(&v,o.data+at,sizeof v);return v;}
template<class T>void put(Object o,std::size_t at,T v){std::memcpy(o.data+at,&v,sizeof v);}
bool advance(Object o,std::size_t at,bool&complete){
 const auto current=get<std::int64_t>(o,at),goal=get<std::int64_t>(o,at+8);
 if(current==goal){complete=true;return true;}
 const auto divisor=get<std::int64_t>(o,at+16);
 if(goal<1||goal>1000000||divisor<1||divisor>1024||current<0||current>goal)return false;
 auto next=current+(goal-current+divisor-1)/divisor;put(o,at,next);if(next>goal){next=goal;put(o,at,next);}
 put(o,at+24,(next*65536)/goal);complete=false;return true;
}
Word interpolate(Word from,Word to,std::uint64_t fraction){
 const Word bits=to-from;std::int32_t delta;std::memcpy(&delta,&bits,4);
 const auto product=std::uint64_t(std::int64_t(delta))*fraction;
 return from+Word(product>>16);
}
}
Status run(Word entry,Object o) noexcept {
 if(!o.id||(o.id&3)||!o.data||o.bytes<0x620||o.bytes>65536||reinterpret_cast<std::uintptr_t>(o.data)>UINTPTR_MAX-o.bytes)return Status::InvalidOwnedInput;
 if(entry==0x14d900||entry==0x14d930){put<std::uint64_t>(o,0x558,0);put<std::uint64_t>(o,0x540,0);put<Word>(o,0x53c,entry==0x14d900?1:0);return Status::Ok;}
 if(entry!=0x14d89c&&entry!=0x14d95c)return Status::UnknownEntry;
 const bool opacity=entry==0x14d89c;const std::size_t flag=opacity?0x504:0x53c,descriptor=opacity?0x518:0x540;
 if(!get<Word>(o,flag))return Status::Ok;bool complete=false;if(!advance(o,descriptor,complete))return Status::UnsupportedDescriptor;
 if(complete)put<Word>(o,flag,0);
 if(opacity){const auto from=get<Word>(o,0x508),to=get<Word>(o,0x50c);const auto value=interpolate(from,to,get<std::uint64_t>(o,0x530));put<Word>(o,0x98,2);put<Word>(o,0x618,value);}
 return Status::Ok;
}
}
