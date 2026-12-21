#include "events.hpp"
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <io.h>
namespace E=eqoa::ntgui_root_events;namespace H=eqoa::ntgui_hierarchy;namespace P=eqoa::ntgui_pointer;
using W=std::uint32_t;
struct Action{W at,kind,a,b,c,d;};
struct Fixture {
 P::State pointer{};H::Queue queue{};H::Widget root{};H::Frame frame{};H::Id focus=0;H::State hierarchy{};
 H::Storage tree{};E::Hooks hooks[3]{{0x65000},{0x66000},{0x67000}};E::State state{};E::Storage storage{};
 Action actions[128]{};W count=0,trace[40000]{},used=0,calls=0;std::int64_t result=0;
 Fixture(){root.id=0x60000;root.composite=1;tree={&root,1,nullptr,0,&frame,1,&focus,1,&queue,&hierarchy,root.id};storage={&pointer,&tree,hooks,3,&state,500};}
 W& rootword(W i){if(i==0)return root.eligibility.enabled;if(i==1)return reinterpret_cast<W&>(root.geometry.x);if(i==2)return reinterpret_cast<W&>(root.geometry.y);return reinterpret_cast<W&>(root.geometry.bias);}
 W& hookword(W i,W j){if(j==0)return hooks[i].enter;if(j==1)return hooks[i].leave;return hooks[i].timer;}
 bool emit(W kind,W a=0,W b=0,W c=0,W d=0,W e=0,W f=0){
  if(used+10>40000)return false;
  const W row[]={kind,a,b,c,d,e,f,queue.head,queue.tail,queue.count};for(auto v:row)trace[used++]=v;++calls;
  for(W i=0;i<count;++i){const auto x=actions[i];if(x.at!=calls)continue;
   if(x.kind==1)rootword(x.a)=x.b;
   else if(x.kind==2)reinterpret_cast<W*>(&queue)[x.a]=x.b;
   else if(x.kind==3)hookword(x.a,x.b)=x.c;
   else if(x.kind==4){if(queue.count<100){auto& out=queue.records[queue.tail];out.words[0]=(out.words[0]&0xffff0000u)|(x.a&65535);out.words[8]=x.b;out.words[5]=x.c;out.words[6]=x.d;queue.tail=(queue.tail+1)%100;++queue.count;}}
   else if(x.kind==5)reinterpret_cast<W*>(&pointer)[x.a]=x.b;
   else if(x.kind==6){const std::uint64_t bits=std::uint64_t(x.a)|(std::uint64_t(x.b)<<32);std::memcpy(&result,&bits,8);}else return false;
  }return true;
 }
 static Fixture& get(void* p){return *static_cast<Fixture*>(p);}
 static bool timer(void* p){return get(p).emit(0,0x609d0);}
 static bool cancel(void* p,W root,W timer){return get(p).emit(1,root,timer);}
 static bool list(void* p,W head,W widget,W payload){return get(p).emit(2,head,widget,payload);}
 static bool dispatch(void* p,W root,const H::Record& e,H::Point at,std::int64_t& result){auto& f=get(p);const auto index=W(&e-f.queue.records);if(!f.emit(3,root,e.words[0]&65535,W(at.x),W(at.y),index,e.words[8]))return false;result=f.result;return true;}
 static bool redraw(void* p,W root){return get(p).emit(4,root);}
};
bool read(void* p,std::size_t n){return std::fread(p,1,n,stdin)==n;}
bool write(const void* p,std::size_t n){return std::fwrite(p,1,n,stdout)==n;}
#ifndef EQOA_ROOT_EVENT_BOUNDARIES
int main(){
 if(_setmode(_fileno(stdin),_O_BINARY)<0||_setmode(_fileno(stdout),_O_BINARY)<0)return 1;
 W cases=0;if(!read(&cases,4)||cases>10000)return 2;
 for(W k=0;k<cases;++k){Fixture f;W clock=0,roots[4],hooks[9];
  if(!read(&f.pointer,48)||!read(&f.queue,sizeof(f.queue))||!read(roots,16)||!read(hooks,36)||!read(&clock,4)||!read(&f.result,8)||!read(&f.count,4)||f.count>128||!read(f.actions,sizeof(Action)*f.count))return 3;
  for(W i=0;i<4;++i)f.rootword(i)=roots[i];
  for(W i=0;i<9;++i)f.hookword(i/3,i%3)=hooks[i];
  const E::Services services{&f,Fixture::timer,Fixture::cancel,Fixture::list,Fixture::dispatch,Fixture::redraw};
  f.hierarchy.clock=clock;
  if(E::pump(f.storage,services)!=E::Status::Ok)return 4;
  for(W i=0;i<4;++i)roots[i]=f.rootword(i);
  for(W i=0;i<9;++i)hooks[i]=f.hookword(i/3,i%3);
  if(!write(&f.pointer,48)||!write(&f.queue,sizeof(f.queue))||!write(roots,16)||!write(hooks,36)||!write(&f.calls,4)||!write(f.trace,f.used*4))return 5;
 }return std::fgetc(stdin)==EOF?0:6;
}
#endif
