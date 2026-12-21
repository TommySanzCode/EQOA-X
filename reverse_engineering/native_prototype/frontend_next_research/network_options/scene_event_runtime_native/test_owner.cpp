#include "owner.hpp"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <memory>
#include <vector>
using namespace eqoa::ntgui_scene_events;namespace R=eqoa::ntgui_scene_bitmap;
namespace {
unsigned checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line%u: %s\n",__LINE__,#x);return 1;}}while(0)
std::vector<std::uint8_t>read_file(const char*p){std::ifstream f(p,std::ios::binary);return{std::istreambuf_iterator<char>(f),{}};}
struct Fixture {
 R::Runtime runtime;R::Storage storage{};Owner owner;std::unique_ptr<std::uint8_t[]>arena;Id root=0,button=0,record=0;Id timer_id=0;bool live_timer=false,fail_allocate=false,fail_release=false,empty=false,reenter=false,action_enabled=false;Word allocations=0,releases=0,errors=0,actions=0,mutation_head=0;bool ready=false;
 Fixture(const std::vector<std::uint8_t>&font,const std::vector<std::uint8_t>&ellipsis,bool enable=false):arena(new std::uint8_t[2*1024*1024]{}),action_enabled(enable){
  if(runtime.bind(storage,arena.get(),2*1024*1024,640,448)!=R::Fault::Ok)return;const R::Resource spans[]={{0x503480,ellipsis.data(),ellipsis.size()}};const eqoa::ntgui_text_draw::State cache{0,1,0,0,0,0};if(runtime.text_resources({font.data(),font.size()},spans,1,cache)!=R::Fault::Ok)return;
  const unsigned char name[]="EventOwnerBoundary";eqoa::ntgui_bitmap_factory::Property p[]={{13,640},{15,448},{0x14,0}};if(runtime.construct({0x1c2a20,0,{name,sizeof name},p,3},root)!=R::Fault::Ok||runtime.construct({0x1c6400,root,{name,sizeof name},nullptr,0},button)!=R::Fault::Ok)return;
  record=root+0x9d0;const Services api{this,live,allocate,release,error,enable?action:nullptr};ready=owner.bind(runtime,storage,api)==Status::Ok;
 }
 Word get(Id id){Word v;std::memcpy(&v,arena.get()+id-0x4000000,4);return v;}void put(Id id,Word v){std::memcpy(arena.get()+id-0x4000000,&v,4);}
 Status event(Word type,Value&result){const Word words[]={type,0,0,0,0,20,30,0,0,0};std::memcpy(arena.get()+record-0x4000000,words,sizeof words);return owner.event(button,record,0,0,result);}
 bool registration(Word function,Value data=0){Word out=0;return runtime.register_event(button,0x58,function,data,out)==R::Fault::Ok&&out==1;}
 static bool live(void*u,Id id,bool&out){auto&f=*static_cast<Fixture*>(u);out=id==f.timer_id&&f.live_timer;for(Word i=0;i<f.storage.callback_count;++i)if(f.storage.callback_objects[i].id==id)out=true;return true;}
 static bool allocate(void*u,Word bytes,Id&out){auto&f=*static_cast<Fixture*>(u);++f.allocations;out=0;if(bytes!=32)return false;if(!f.empty){if(!f.timer_id){f.timer_id=Word(0x4000000+f.storage.arena_used);f.storage.arena_used+=32;}else if(f.live_timer)return false;f.live_timer=true;out=f.timer_id;}
  if(f.reenter){f.reenter=false;Value out=0;f.owner.event(f.button,f.record,0,0,out);}return !f.fail_allocate;
 }
 static bool release(void*u,Id id){auto&f=*static_cast<Fixture*>(u);++f.releases;if(f.fail_release)return false;if(id!=f.timer_id||!f.live_timer)return false;f.live_timer=false;return true;}
 static bool error(void*u,Id id){auto&f=*static_cast<Fixture*>(u);++f.errors;return id==0x4fcda8;}
 static bool action(void*u,Id function,Value widget,Value userdata,Payload p){auto&f=*static_cast<Fixture*>(u);++f.actions;if(!f.action_enabled||function!=0x700010||widget!=f.button||userdata!=0xfedcba9876543210ull||p.words!=1||p.data[0]!=12)return false;if(f.mutation_head)f.put(f.mutation_head,0);return true;}
};
}
int main(int argc,char**argv){if(argc!=3)return 2;const auto font=read_file(argv[1]),ellipsis=read_file(argv[2]);
 {Owner o;Value out=123;CHECK(o.event(1,2,0,0,out)==Status::InvalidBinding&&out==123);CHECK(o.advance(1)==Status::InvalidBinding);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);const Services api;CHECK(f->owner.bind(f->runtime,f->storage,api)==Status::AlreadyBound);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);Value out=0x1122334455667788ull;CHECK(f->event(5,out)==Status::Ok&&out==1);CHECK(f->allocations==1&&f->live_timer&&f->get(f->button+0x560)==f->timer_id&&f->get(f->button+0x564)==1);f->storage.geometry_globals[10]=20;CHECK(f->owner.advance(f->root)==Status::Ok);CHECK(f->releases==1&&!f->live_timer&&!f->get(f->button+0x560)&&!f->get(f->button+0x564));}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);Value out=99;const Value args[]={0,f->button,0x14eed4};CHECK(f->owner.execute(0x14ef48,f->button,args,3,out)==Status::Ok&&out==0&&f->allocations==0);out=99;CHECK(f->owner.execute(0x14ef48,0,args,3,out)==Status::Ok&&out==0);const Value timer[]={123};out=99;CHECK(f->owner.execute(0x14efd0,0,timer,1,out)==Status::Ok&&out==99);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);f->empty=true;Value out=99;CHECK(f->event(5,out)==Status::Ok&&out==1);CHECK(f->errors==1&&f->allocations==1&&!f->live_timer&&f->get(f->button+0x560)==0&&f->get(f->button+0x91c)==1);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);f->fail_allocate=true;Value out=99;CHECK(f->event(5,out)==Status::ServiceFailure&&out==99);CHECK(f->owner.failed_entry()==0x11b6f0&&f->live_timer&&f->get(f->button+0x4f0)==5&&f->get(f->button+0x564)==1);CHECK(f->get(f->button+0x560)==0&&f->get(f->button+0x91c)==0);const auto calls=f->allocations;CHECK(f->event(6,out)==Status::ServiceFailure&&f->allocations==calls);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);f->reenter=true;Value out=99;CHECK(f->event(5,out)==Status::Reentrant&&out==99);CHECK(f->owner.failed_entry()==0x14e434&&f->live_timer&&f->get(f->button+0x560)==0&&f->get(f->button+0x91c)==0);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);Value out=99;CHECK(f->event(5,out)==Status::Ok);f->fail_release=true;f->storage.geometry_globals[10]=20;CHECK(f->owner.advance(f->root)==Status::ServiceFailure);CHECK(f->owner.failed_entry()==0x11b728&&f->live_timer&&f->get(f->root+0x9d0+0xfbc)==0&&f->get(f->button+0x560)==f->timer_id);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready&&f->registration(0x700010));const Word payload[]={12};CHECK(f->owner.callbacks(f->get(f->button+0x59c),f->button,payload,1)==Status::UnsupportedMethod);CHECK(f->owner.failed_entry()==0x700010&&f->actions==0&&f->runtime.failure().fault==R::Fault::Ok);}
 {auto f=std::make_unique<Fixture>(font,ellipsis,true);CHECK(f->ready&&f->registration(0x700010,0xfedcba9876543210ull)&&f->registration(0x700010,0xfedcba9876543210ull));f->mutation_head=f->get(f->button+0x59c);const Word payload[]={12};CHECK(f->owner.callbacks(f->mutation_head,f->button,payload,1)==Status::Ok&&f->actions==1);CHECK(f->get(f->mutation_head)==0);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready&&f->registration(0x109fb0));const Word payload[]={12};for(unsigned i=0;i<2;++i){CHECK(f->owner.callbacks(f->get(f->button+0x59c),f->button,payload,1)==Status::Ok);CHECK(f->owner.callback_state().budget==16383);}for(unsigned i=0;i<2;++i){CHECK(f->owner.advance(f->root)==Status::Ok);CHECK(f->owner.timer_state().budget==16383);}}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);Value out=99;CHECK(f->owner.event(f->button,0x7000000,0,0,out)==Status::UnmappedField&&out==99);CHECK(f->owner.failed_entry()==0x7000000);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);Value out=99;CHECK(f->owner.event(0x123456,f->record,0,0,out)==Status::UnknownObject&&out==99);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);auto&out=*reinterpret_cast<Value*>(f->arena.get());const auto before=out;CHECK(f->owner.event(f->button,f->record,0,0,out)==Status::InvalidArgument);CHECK(f->owner.status()==Status::Ok&&out==before);}
 {auto f=std::make_unique<Fixture>(font,ellipsis);CHECK(f->ready);Value out=99;const Value args[5]{};CHECK(f->owner.execute(0x14ef48,f->root,args,5,out)==Status::InvalidArgument);CHECK(f->owner.status()==Status::Ok&&out==99);}
 std::printf("%u retained event owner assertions passed\n",checks);return 0;
}
