#include "label.hpp"
#include <cstring>
namespace eqoa::ntgui_label {
namespace {
Word load(Object o,std::size_t at){Word v;std::memcpy(&v,o.data+at,4);return v;}
void store(Object o,std::size_t at,Word v){std::memcpy(o.data+at,&v,4);}
bool overlaps(const void* a,std::size_t an,const void* b,std::size_t bn){if(!an||!bn)return false;auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n;}
Status fail(State& s,Status v){if(s.status==Status::Ok)s.status=v;return s.status;}
bool callback_overlap(const Services& f,const void*p,std::size_t n){
 if(f.callback_services&&overlaps(p,n,f.callback_services,sizeof(*f.callback_services)))return true;
 if(!f.callbacks)return false;
 if(overlaps(p,n,f.callbacks,sizeof(*f.callbacks)))return true;
 const auto& c=*f.callbacks;
 return (c.state&&overlaps(p,n,c.state,sizeof(*c.state)))||
  (c.nodes&&overlaps(p,n,c.nodes,std::size_t(c.count)*sizeof(*c.nodes)))||
  (c.frames&&overlaps(p,n,c.frames,std::size_t(c.capacity)*sizeof(*c.frames)));
}
struct Guard {State& state;~Guard(){state.busy=false;}};
class Engine {
 State& state;const Services& services;Object object;String prior[2]{};Word copies=0;
 bool accept(bool okay){if(state.status!=Status::Ok)return false;if(!okay)fail(state,Status::ServiceFailure);return okay;}
 bool duplicate(Id id,Id& result){
  if(!services.resolve||!services.allocate){fail(state,Status::MissingService);return false;}
  String input{};if(!accept(services.resolve(services.user,id,input)))return false;
  if(input.id!=id||input.bytes>65536||!span(input.data,input.bytes)||overlaps(input.data,input.bytes,&input,sizeof(input))||overlaps(input.data,input.bytes,this,sizeof(*this))||overlaps(input.data,input.bytes,&state,sizeof(state))||overlaps(input.data,input.bytes,&services,sizeof(services))){fail(state,Status::InvalidOwnedInput);return false;}
  std::size_t bytes=0;while(bytes<input.bytes&&input.data[bytes])++bytes;
  if(bytes==input.bytes){fail(state,Status::UnterminatedString);return false;}++bytes;
  String allocated{};if(!accept(services.allocate(services.user,Word(bytes),allocated)))return false;
  if(!allocated.id){if(allocated.data||allocated.bytes){fail(state,Status::InvalidAllocation);return false;}result=0;return true;}
  if(allocated.bytes<bytes||allocated.bytes>65536||!span(allocated.data,allocated.bytes)||allocated.id==input.id||allocated.id==object.id||overlaps(allocated.data,allocated.bytes,input.data,input.bytes)||overlaps(allocated.data,allocated.bytes,object.data,object.bytes)||overlaps(allocated.data,allocated.bytes,&state,sizeof(state))||overlaps(allocated.data,allocated.bytes,&services,sizeof(services))||overlaps(allocated.data,allocated.bytes,&allocated,sizeof(allocated))||overlaps(allocated.data,allocated.bytes,&input,sizeof(input))||overlaps(allocated.data,allocated.bytes,this,sizeof(*this))||overlaps(allocated.data,allocated.bytes,&result,sizeof(result))){fail(state,Status::InvalidAllocation);return false;}
  if(callback_overlap(services,allocated.data,allocated.bytes)){fail(state,Status::InvalidAllocation);return false;}
  for(Word i=0;i<copies;++i)if(allocated.id==prior[i].id||overlaps(allocated.data,allocated.bytes,prior[i].data,prior[i].bytes)){fail(state,Status::InvalidAllocation);return false;}
  prior[copies++]=allocated;
  // Original strlen runs before allocation; memcpy reads the live input after
  // allocation using that saved byte count, including its original terminator.
  std::memcpy(allocated.data,input.data,bytes);result=allocated.id;return true;
 }
 bool refresh(){
  Id text=load(object,0x928);
  if(!text){store(object,0x930,0);return true;}
  if(!services.measure){fail(state,Status::MissingService);return false;}
  Word bounds[4]{};
  if(!accept(services.measure(services.user,text,load(object,0x9b8),load(object,0x9ac),bounds)))return false;
  float left,right;std::memcpy(&left,bounds+2,4);std::memcpy(&right,bounds+3,4);
  const float extent=right-left;
  if(!(extent>=-2147483648.0f&&extent<2147483648.0f)){fail(state,Status::MeasurementBoundary);return false;}
  store(object,0x930,Word(static_cast<std::int32_t>(extent)));return true;
 }
public:
 Engine(State&s,const Services&f,Object o):state(s),services(f),object(o){}
 void pre(){store(object,0x980,0);store(object,0x928,0);store(object,0x924,0);}
 void middle(){
  Id id=load(object,0x984),copy=0;
  if(id&&!duplicate(id,copy))return;
  store(object,0x924,copy);store(object,0x984,0);
  Word token=0;
  if(services.context_token&&!accept(services.context_token(services.user,token)))return;
  store(object,0x934,token);
  if(services.context_info&&!accept(services.context_info(services.user,{object.data+0x938,object.bytes-0x938})))return;
  id=load(object,0x988);copy=0;
  if(id&&!duplicate(id,copy))return;
  store(object,0x928,copy);store(object,0x988,0);refresh();
 }
 void measure(){refresh();}
 void destroy(){
  Id head=load(object,0x980);
  if(head){
   if(!services.callbacks||!services.callback_services){fail(state,Status::MissingService);return;}
   if(ntgui_callbacks::destroy(*services.callbacks,*services.callback_services,head)!=ntgui_callbacks::Status::Ok){fail(state,Status::CallbackFailure);return;}
   if(state.status!=Status::Ok)return;
   store(object,0x980,0);
  }
  Id text=load(object,0x924);
  if(text){if(!services.release){fail(state,Status::MissingService);return;}if(!accept(services.release(services.user,text)))return;}
  text=load(object,0x928);
  if(text){if(!services.release){fail(state,Status::MissingService);return;}accept(services.release(services.user,text));}
  // Original destructor leaves the old owned string IDs in the dying image.
 }
};
}
Status run(State& state,const Services& services,Word entry,Object object) noexcept {
 if(state.status!=Status::Ok)return state.status;
 if(state.busy)return fail(state,Status::Reentrant);
 if(!object.id||object.bytes<2528||object.bytes>65536||!span(object.data,object.bytes)||overlaps(object.data,object.bytes,&state,sizeof(state))||overlaps(object.data,object.bytes,&services,sizeof(services))||overlaps(&state,sizeof(state),&services,sizeof(services)))return fail(state,Status::InvalidOwnedInput);
 if(services.callback_services&&!span(services.callback_services,sizeof(*services.callback_services)))return fail(state,Status::InvalidOwnedInput);
 if(services.callbacks&&(!span(services.callbacks,sizeof(*services.callbacks))||overlaps(services.callbacks,sizeof(*services.callbacks),object.data,object.bytes)||overlaps(services.callbacks,sizeof(*services.callbacks),&state,sizeof(state))||overlaps(services.callbacks,sizeof(*services.callbacks),&services,sizeof(services))))return fail(state,Status::InvalidOwnedInput);
 if(services.callbacks&&(services.callbacks->count>65536||services.callbacks->capacity>65536))return fail(state,Status::InvalidOwnedInput);
 if(services.callbacks){const auto&c=*services.callbacks;if((c.count&&!span(c.nodes,std::size_t(c.count)*sizeof(*c.nodes)))||(c.capacity&&!span(c.frames,std::size_t(c.capacity)*sizeof(*c.frames)))||(c.state&&!span(c.state,sizeof(*c.state))))return fail(state,Status::InvalidOwnedInput);}
 if(callback_overlap(services,object.data,object.bytes)||callback_overlap(services,&state,sizeof(state))||callback_overlap(services,&services,sizeof(services)))return fail(state,Status::InvalidOwnedInput);
 if(entry!=0x154428&&entry!=0x154464&&entry!=0x1544e0&&entry!=0x15453c)return fail(state,Status::UnknownEntry);
 state.busy=true;Guard guard{state};Engine engine(state,services,object);
 if(entry==0x154428)engine.pre();else if(entry==0x154464)engine.middle();else if(entry==0x1544e0)engine.measure();else engine.destroy();
 return state.status;
}
}
