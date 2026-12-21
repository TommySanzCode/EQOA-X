#include "events.hpp"
#include <cstddef>
#include <cstring>
namespace eqoa::ntgui_root_events {
namespace {
bool apart(const void* a,std::size_t an,const void* b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x>=an:x-y>=bn;}
std::int32_t sw(Word w){std::int32_t v;std::memcpy(&v,&w,4);return v;}
Status fail(State& s,Status value){if(s.status==Status::Ok)s.status=value;return s.status;}
struct Guard {State& s;~Guard(){s.busy=false;}};
bool valid(const Storage& s,const Services& f){
 if(!s.pointer||!s.tree||!s.hooks||!s.hook_count||s.hook_count>65535||!s.state||!s.event_budget||s.event_budget>1000000)return false;
 const auto& t=*s.tree;
 if(!t.widgets||!t.widget_count||t.widget_count>65535||!t.frames||!t.frame_capacity||t.frame_capacity>65535||!t.focus_scratch||!t.focus_capacity||t.focus_capacity>65535||!t.queue||!t.state||!t.root||t.link_count>65535||(!t.links&&t.link_count))return false;
 const void* p[]={&s,&f,s.pointer,s.tree,s.hooks,s.state,t.widgets,t.links,t.frames,t.focus_scratch,t.queue,t.state};
 const std::size_t n[]={sizeof(s),sizeof(f),sizeof(*s.pointer),sizeof(*s.tree),sizeof(Hooks)*s.hook_count,sizeof(*s.state),sizeof(hierarchy::Widget)*t.widget_count,sizeof(hierarchy::Link)*t.link_count,sizeof(hierarchy::Frame)*t.frame_capacity,sizeof(Id)*t.focus_capacity,sizeof(*t.queue),sizeof(*t.state)};
 for(unsigned i=0;i<12;++i)for(unsigned j=i+1;j<12;++j)if(n[i]&&n[j]&&!apart(p[i],n[i],p[j],n[j]))return false;
 for(Word i=0;i<s.hook_count;++i){if(!s.hooks[i].widget)return false;for(Word j=0;j<i;++j)if(s.hooks[i].widget==s.hooks[j].widget)return false;}
 for(Word i=0;i<t.widget_count;++i){if(!t.widgets[i].id)return false;for(Word j=0;j<i;++j)if(t.widgets[i].id==t.widgets[j].id)return false;}
 return t.queue->head<100&&t.queue->tail<100&&t.queue->count<=100;
}
class Engine {
 Storage& s;const Services& f;
 bool accept(bool okay){if(s.state->status!=Status::Ok)return false;if(!okay)fail(*s.state,Status::ServiceFailure);return okay;}
 Hooks* hook(Id id){for(Word i=0;i<s.hook_count;++i)if(s.hooks[i].widget==id)return &s.hooks[i];fail(*s.state,Status::InvalidId);return nullptr;}
 hierarchy::Widget* root(){for(Word i=0;i<s.tree->widget_count;++i)if(s.tree->widgets[i].id==s.tree->root)return &s.tree->widgets[i];fail(*s.state,Status::InvalidId);return nullptr;}
public:
 Engine(Storage& a,const Services& b):s(a),f(b){}
 void run(Word clock){
  if(!root())return;
  if(ntgui_pointer::produce(*s.pointer,*s.tree->queue,clock)!=ntgui_pointer::Status::Ok){fail(*s.state,Status::PointerFailure);return;}
  if(!accept(f.advance_timers(f.user)))return;
  auto* r=root();if(!r)return;
  if(!r->eligibility.enabled){accept(f.redraw(f.user,r->id));return;}
  while(true){
   if(s.tree->queue->count&&s.state->popped==s.event_budget){fail(*s.state,Status::EventBudget);return;}
   const Record* e=nullptr;
   if(hierarchy::pop(*s.tree,e)!=hierarchy::Status::Ok){fail(*s.state,Status::HierarchyFailure);return;}
   if(!e)return;
   ++s.state->popped;const Word type=e->words[0]&65535;
   if(!type)continue;
   if(type==14){auto* h=hook(e->words[8]);if(!h||!accept(f.invoke_list(f.user,h->enter,h->widget,0)))return;}
   else if(type==15){
    auto* h=hook(e->words[8]);if(!h||!accept(f.cancel_timer(f.user,s.tree->root,h->timer)))return;
    h=hook(e->words[8]);if(!h)return;h->timer=0;
    h=hook(e->words[8]);if(!h||!accept(f.invoke_list(f.user,h->leave,h->widget,0)))return;
   }else{
    r=root();if(!r)return;
    const hierarchy::Point at{sw(0u-(Word(r->geometry.x)+Word(r->geometry.bias))),sw(0u-(Word(r->geometry.y)+Word(r->geometry.bias)))};
    std::int64_t result=0;
    if(!accept(f.dispatch_root(f.user,r->id,*e,at,result)))return;
    if(result==0&&!accept(f.redraw(f.user,s.tree->root)))return;
   }
  }
 }
};
}
Status pump(Storage& storage,const Services& services) noexcept {
 if(!valid(storage,services))return Status::InvalidStorage;
 auto& s=*storage.state;if(s.status!=Status::Ok)return s.status;
 if(s.busy)return fail(s,Status::Reentrant);
 if(storage.tree->state->status!=hierarchy::Status::Ok||storage.tree->state->busy)return fail(s,Status::HierarchyFailure);
 if(!services.advance_timers||!services.cancel_timer||!services.invoke_list||!services.dispatch_root||!services.redraw)return fail(s,Status::InvalidService);
 s.busy=true;s.popped=0;Guard guard{s};Engine engine(storage,services);engine.run(storage.tree->state->clock);return s.status;
}
hierarchy::Status dispatch_hierarchy(hierarchy::Storage& storage,const hierarchy::Services& services,Id root,const Record& record,hierarchy::Point at,std::int64_t& result) noexcept {
 const hierarchy::Event e{std::uint16_t(record.words[0]),{sw(record.words[5]),sw(record.words[6])}};
 return hierarchy::dispatch(storage,services,root,e,at,result);
}
}
