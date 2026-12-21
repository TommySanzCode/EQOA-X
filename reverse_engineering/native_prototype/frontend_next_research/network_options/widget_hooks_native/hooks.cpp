#include "hooks.hpp"
#include <cstring>
namespace eqoa::ntgui_widget_hooks {namespace {
bool span(const void*p,std::size_t n){return p&&n&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n;}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){if(!an||!bn)return false;auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
Word get(Object o,std::size_t at){Word v;std::memcpy(&v,o.data+at,4);return v;}
void put(Object o,std::size_t at,Word v){std::memcpy(o.data+at,&v,4);}
Status fail(State&s,Status v){if(s.status==Status::Ok)s.status=v;return s.status;}
class Engine {
 State&state;const Services&services;Object object;const Display&display;
 bool accept(bool okay){if(state.status!=Status::Ok)return false;if(!okay)fail(state,Status::ServiceFailure);return okay;}
 bool method(Id class_id,Word slot,Id&address){if(!services.resolve){fail(state,Status::MissingService);return false;}return accept(services.resolve(services.user,class_id,slot,address));}
 bool call(Id address){if(!address||!services.call){fail(state,Status::MissingService);return false;}return accept(services.call(services.user,address,object));}
public:
 Engine(State&s,const Services&v,Object o,const Display&d):state(s),services(v),object(o),display(d){}
 void pre(Word offset,Word count){for(Word i=0;i<count;++i)put(object,offset+i*4,0);}
 void final(){Id head=get(object,0x568);if(!head)return;if(!services.callbacks){fail(state,Status::MissingService);return;}accept(services.callbacks(services.user,head,object,0));}
 void composite(){
  if(!services.packet){fail(state,Status::MissingService);return;}
  if(!accept(services.packet(services.user,0x150200,object)))return;
  // Exact152678 sentinel: unused word+4 and trailing words are not cleared.
  put(object,0x840,0);put(object,0x84c,object.id+0x840);put(object,0x848,object.id+0x840);put(object,0x850,0);
  put(object,0x854,0);Word width=display.width,height=display.height;
  Id class_id=get(object,0x4c);
  put(object,0x858,1);put(object,0x820,width<<4);put(object,0x824,height<<4);put(object,0x810,0);
  Id address=0;if(!method(class_id,0x130,address))return;
  put(object,0x814,0);put(object,0x818,0);put(object,0x81c,0);put(object,0x864,0);
  if(!call(address))return;
  // The first live class method may replace the object's class pointer.
  if(!method(get(object,0x4c),0x12c,address))return;
  call(address);
 }
};
}
Status run(State&state,const Services&services,Word entry,Object object,const Display&display) noexcept {
 // Validate ownership without touching State: it may itself alias the image.
 const void*p[]={object.data,&state,&services,&display};const std::size_t n[]={object.bytes,sizeof(state),sizeof(services),sizeof(display)};
 for(Word i=0;i<4;++i){if(!span(p[i],n[i]))return Status::InvalidOwnedInput;for(Word j=i+1;j<4;++j)if(overlap(p[i],n[i],p[j],n[j]))return Status::InvalidOwnedInput;}
 if(state.status!=Status::Ok)return state.status;
 if(state.busy)return fail(state,Status::Reentrant);
 if(entry!=0x14d344&&entry!=0x14d36c&&entry!=0x161d94&&entry!=0x14fc5c)return fail(state,Status::UnknownEntry);
 const std::size_t minimum=entry==0x161d94?2608:entry==0x14fc5c?2160:1568;
 if(!object.id||object.bytes<minimum||object.bytes>65536||!span(object.data,object.bytes))return fail(state,Status::InvalidOwnedInput);
 state.busy=true;struct Guard{State&s;~Guard(){s.busy=false;}}guard{state};Engine engine(state,services,object,display);
 if(entry==0x14d344)engine.pre(0x568,14);else if(entry==0x161d94)engine.pre(0x918,1);else if(entry==0x14d36c)engine.final();else engine.composite();
 return state.status;
}
}
