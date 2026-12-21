#include "runtime.hpp"
#include <cstring>
namespace eqoa::ntgui_scene_bitmap {
namespace {
#include "event_catalog.inc"
Word word(Object object,unsigned at){Word value;std::memcpy(&value,object.data+at,4);return value;}
struct Allocation {
 Storage& storage;Object allocated{};
 static bool allocate(void* p,Word bytes,Word& id){auto& a=*static_cast<Allocation*>(p);auto& s=a.storage;
  if(bytes!=32||a.allocated.id||s.callback_count>=128)return false;id=0;if(bytes>s.arena_bytes-s.arena_used)return true;
  a.allocated={Word(0x4000000+s.arena_used),s.arena+s.arena_used,bytes};std::memset(a.allocated.data,0,bytes);s.arena_used+=bytes;++s.allocations;
  s.callback_objects[s.callback_count++]=a.allocated;id=a.allocated.id;return true;
 }
};
}
Fault Runtime::register_event(Word object,Word event,Word function,std::uint64_t user_data,Word& result) noexcept {
 if(!storage_)return Fault::InvalidStorage;if(failure_.fault!=Fault::Ok)return failure_.fault;
 auto& s=*storage_;const auto live=find(object);if(!live.id){fail(Fault::UnknownParent,0x14ca54,object);return failure_.fault;}
 Word cls=word(live,0x4c),offset=0;bool found=false;
 for(unsigned depth=0;cls;++depth){
  if(depth==8){fail(Fault::ComponentFailure,0x14ca54,object);return failure_.fault;}
  Word table=0,count=0;if(!method(cls,0x64,table)||!method(cls,0x68,count))return failure_.fault;
  const EventTable* selected=nullptr;for(const auto& t:event_tables)if(t.address==table&&t.count==count){selected=&t;break;}
  if(!selected){fail(Fault::UnsupportedMethod,0x15243c,object,table);return failure_.fault;}
  for(std::size_t i=0;i<selected->callbacks;++i)if(selected->entries[i].key==event){offset=selected->entries[i].offset;found=true;break;}
  if(found)break;if(!method(cls,0,cls))return failure_.fault;
 }
 if(!found){result=0;return failure_.fault;}
 if(offset>live.bytes||4>live.bytes-offset||s.callback_count>=128){fail(Fault::InvalidStorage,0x14ca54,object);return failure_.fault;}
 const Word previous_count=s.callback_count;
 for(Word i=0;i<previous_count;++i){const auto o=s.callback_objects[i];s.callback_scratch[i]={o.id,{}};std::memcpy(s.callback_scratch[i].words,o.data,32);}
 s.callback_scratch[previous_count]={Word(0x4000000+s.arena_used),{}};
 ntgui_callbacks::State state{ntgui_callbacks::Status::Ok,0,1024};ntgui_callbacks::Storage view{s.callback_scratch,previous_count+1,s.callback_frames,8,&state};
 Allocation allocator{s};const ntgui_callbacks::Services services{&allocator,Allocation::allocate,nullptr,nullptr};Word next=0;
 const auto status=ntgui_callbacks::prepend(view,services,word(live,offset),function,user_data,next);
 if(allocator.allocated.id)std::memcpy(allocator.allocated.data,s.callback_scratch[previous_count].words,32);
 if(status!=ntgui_callbacks::Status::Ok){fail(Fault::ComponentFailure,0x15140c,object,Word(status));return failure_.fault;}
 std::memcpy(live.data+offset,&next,4);++s.registrations;result=1;return failure_.fault;
}
Fault Runtime::bind_help(Word object,Word text) noexcept {
 if(!storage_)return Fault::InvalidStorage;if(failure_.fault!=Fault::Ok)return failure_.fault;
 ntgui_label::String string{};if(!label_resolve_cb(this,text,string))return failure_.fault;
 std::size_t n=0;while(n<string.bytes&&string.data[n])++n;if(n==string.bytes){fail(Fault::MissingTextResource,0x1a1954,text);return failure_.fault;}
 if(n){Word result=0;if(register_event(object,6,0x10dab0,text,result)!=Fault::Ok)return failure_.fault;register_event(object,7,0x10db28,0,result);}
 return failure_.fault;
}
}
