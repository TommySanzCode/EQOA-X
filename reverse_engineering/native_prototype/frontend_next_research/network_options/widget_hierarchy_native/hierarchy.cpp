#include "hierarchy.hpp"
#include <cstring>
namespace eqoa::ntgui_hierarchy {
namespace {
std::int32_t sw(Word w){std::int32_t v;std::memcpy(&v,&w,4);return v;}
std::int32_t add(std::int32_t a,std::int32_t b){return sw(Word(a)+Word(b));}
struct Guard{State& state;~Guard(){state.busy=false;}};
bool disjoint(const void* a,Word an,const void* b,Word bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x>=an:x-y>=bn;}
bool valid(const Storage& s){
 if(!s.widgets||!s.widget_count||!s.frames||!s.frame_capacity||!s.focus_scratch||!s.focus_capacity||!s.queue||!s.state||!s.root||(!s.links&&s.link_count))return false;
 if(s.widget_count>65535||s.link_count>65535||s.frame_capacity>65535||s.focus_capacity>65535)return false;
 const void* p[]={s.widgets,s.links,s.frames,s.focus_scratch,s.queue,s.state};
 const Word n[]={Word(sizeof(Widget))*s.widget_count,Word(sizeof(Link))*s.link_count,Word(sizeof(Frame))*s.frame_capacity,Word(sizeof(Id))*s.focus_capacity,Word(sizeof(Queue)),Word(sizeof(State))};
 for(Word i=0;i<6;++i)for(Word j=i+1;j<6;++j)if(n[i]&&n[j]&&!disjoint(p[i],n[i],p[j],n[j]))return false;
 if(s.queue->head>=100||s.queue->tail>=100||s.queue->count>100)return false;
 for(Word i=0;i<s.widget_count;++i){if(!s.widgets[i].id)return false;for(Word j=0;j<i;++j)if(s.widgets[j].id==s.widgets[i].id)return false;}
 return true;
}
bool outside(const Storage& s,const void* address,Word bytes){
 return disjoint(address,bytes,s.widgets,Word(sizeof(Widget))*s.widget_count)&&
  (!s.link_count||disjoint(address,bytes,s.links,Word(sizeof(Link))*s.link_count))&&
  disjoint(address,bytes,s.frames,Word(sizeof(Frame))*s.frame_capacity)&&
  disjoint(address,bytes,s.focus_scratch,Word(sizeof(Id))*s.focus_capacity)&&
  disjoint(address,bytes,s.queue,sizeof(Queue))&&disjoint(address,bytes,s.state,sizeof(State));
}
class Engine {
 Storage& s;const Services& f;const Event& e;Word depth=0;
 bool fail(Status status){if(s.state->status==Status::Ok)s.state->status=status;return false;}
 bool accept(bool okay){if(s.state->status!=Status::Ok)return false;return okay||fail(Status::ServiceFailure);}
 Widget* widget(Id id){for(Word i=0;i<s.widget_count;++i)if(s.widgets[i].id==id)return &s.widgets[i];fail(Status::InvalidId);return nullptr;}
 Link* link(Word index){if(!index||index>s.link_count){fail(Status::InvalidLink);return nullptr;}return &s.links[index-1];}
 bool next(Widget& w,Word previous,Word& result){
  Word index=w.first_link;
  if(previous){auto* before=link(previous);if(!before)return false;index=before->next;}
  for(Word visits=0;index;++visits){if(visits>=s.link_count)return fail(Status::Cycle);auto* node=link(index);if(!node)return false;if(node->active){result=index;return true;}index=node->next;}
  result=0;return true;
 }
 bool root(Id id,Id& result){
  Id at=id;Word steps=0;
  while(true){if(++steps>s.widget_count)return fail(Status::Cycle);auto* w=widget(at);if(!w)return false;if(w->cached_root){if(!widget(w->cached_root))return false;result=w->cached_root;break;}if(!w->parent){result=w->composite?w->id:0;break;}at=w->parent;}
  // Unwind the source's parent recursion without automatic recursion storage.
  at=id;for(Word i=1;i<steps;++i){auto* w=widget(at);if(!w)return false;const Id parent=w->parent;w->cached_root=result;at=parent;}
  return true;
 }
 bool append(Id owner,Word type,Id target){
  Id r=0;if(!root(owner,r))return false;if(r!=s.root)return fail(Status::InvalidRoot);
  auto& q=*s.queue;if(q.head>=100||q.tail>=100||q.count>100)return fail(Status::InvalidStorage);
  if(q.count==100)return true; // Source151ee8 returns null; callers keep going.
  auto& out=q.records[q.tail];out.words[0]=(out.words[0]&0xffff0000u)|(type&0xffffu);
  out.words[2]=s.state->clock;out.words[3]=(s.state->clock&0x80000000u)?0xffffffffu:0;
  out.words[4]=1;out.words[5]=q.x;out.words[6]=q.y;out.words[7]=q.extra;
  if(type==14||type==15)out.words[8]=target;
  q.tail=(q.tail+1u)%100u;++q.count;return true;
 }
 bool capture_any(Id id,bool& value){Id r=0;if(!root(id,r))return false;value=r==s.root&&s.state->capture!=0;return true;}
 bool clear_focus(Id owner){
  Word used=0;Id current=owner;
  while(true){
   if(used>=s.focus_capacity)return fail(Status::DepthExceeded);
   for(Word i=0;i<used;++i)if(s.focus_scratch[i]==current)return fail(Status::Cycle);
   s.focus_scratch[used++]=current;auto* w=widget(current);if(!w)return false;
   if(!w->focus.focused_child)break;
   auto* old=widget(w->focus.focused_child);if(!old)return false;if(!old->composite)break;
   Word cursor=0,seen=0;bool found=false;
   while(true){if(!next(*old,cursor,cursor))return false;if(!cursor)break;if(++seen>s.link_count)return fail(Status::Cycle);auto* node=link(cursor);if(!node)return false;if(node->widget==old->focus.focused_child){found=true;break;}}
   if(!found)break;
   current=old->id;
  }
  while(used){auto* owner_widget=widget(s.focus_scratch[--used]);if(!owner_widget)return false;const Id old=owner_widget->focus.focused_child;if(old){if(!append(old,15,old))return false;owner_widget->focus.focused_child=0;}}
  return true;
 }
 bool focus(Frame& frame){
  auto* owner=widget(frame.owner);auto* current=link(frame.cursor);if(!owner||!current)return false;
  if(owner->focus.focused_child==current->widget)return true;
  if(!clear_focus(owner->id))return false;
  current=link(frame.cursor);if(!current)return false;
  if(!append(owner->id,14,current->widget))return false;
  current=link(frame.cursor);if(!current)return false;owner->focus.focused_child=current->widget;return true;
 }
 bool push(Id owner,Point incoming){
  if(depth>=s.frame_capacity)return fail(Status::DepthExceeded);
  for(Word i=0;i<depth;++i)if(s.frames[i].owner==owner)return fail(Status::Cycle);
  auto* w=widget(owner);if(!w||!w->composite)return fail(Status::InvalidId);
  auto& a=s.frames[depth];a={};a.owner=owner;a.pointer=ntgui_hit::pointer_event(e.type);
  if(!capture_any(owner,a.capture_any))return false;
  a.translation={add(incoming.x,add(w->geometry.x,w->geometry.bias)),add(incoming.y,add(w->geometry.y,w->geometry.bias))};++depth;return true;
 }
 bool hit(Id id,Point translation,Point pointer,std::int64_t& value){auto* w=widget(id);if(!w)return false;if(w->external_hit){if(!f.hit)return fail(Status::InvalidService);return accept(f.hit(f.user,id,translation,pointer,value));}value=ntgui_hit::contains(w->rectangle,w->hit_bypass,translation,pointer);return true;}
 static Engine& self(void* p){return *static_cast<Engine*>(p);}
 static bool lh(void* p,Id id,Point a,Point b,std::int64_t& out){return self(p).hit(id,a,b,out);}
 static bool lic(void* p,Id id,std::int64_t& out){auto& a=self(p);Id r=0;if(!a.root(id,r))return false;out=r==a.s.root&&a.s.state->capture==id;return true;}
 static bool lc(void* p,Id id,std::int64_t& out){auto& a=self(p);Id r=0;if(!a.root(id,r))return false;out=0;if(r!=a.s.root||a.s.state->capture)return true;a.s.state->capture=id;if(!a.accept(a.f.capture_notify(a.f.user,id))||!a.append(r,1,0))return false;out=1;return true;}
 static bool lr(void* p,Id id,std::int64_t& out){auto& a=self(p);Id r=0;if(!a.root(id,r))return false;out=0;if(r!=a.s.root||!a.s.state->capture)return true;if(!a.accept(a.f.release_notify(a.f.user,a.s.state->capture))||!a.append(r,1,0))return false;a.s.state->capture=0;out=1;return true;}
 static bool lrd(void* p,Id id){auto& a=self(p);return a.accept(a.f.redraw(a.f.user,id));}
 static bool lro(void* p,Id id){auto& a=self(p);Id r=0;if(!a.root(id,r))return false;return r!=a.s.root||a.append(r,1,0);}
 static bool ll(void* p,Id owner,Id old){return !old||self(p).append(owner,15,old);}
 static bool le(void* p,Id id,const Event& e,Point at,std::int64_t& out){auto& a=self(p);return a.accept(a.f.leaf_event(a.f.user,id,e,at,out));}
public:
 Engine(Storage& storage,const Services& services,const Event& event):s(storage),f(services),e(event){}
 bool run(Id start,Point incoming,std::int64_t& result){
  if(!push(start,incoming))return false;
  std::int64_t child_result=0;
  while(depth){
   auto& frame=s.frames[depth-1];auto* owner=widget(frame.owner);if(!owner)return false;
   if(frame.phase==1){frame.phase=0;if(child_result){if(!focus(frame))return false;child_result=1;--depth;continue;}}
   if(!next(*owner,frame.cursor,frame.cursor))return false;
   if(!frame.cursor){
    if(!clear_focus(owner->id))return false;
    child_result=0;
    if(!owner->suppress_base){std::int64_t ignored=0;if(!accept(f.base_event(f.user,owner->id,e,frame.translation,ignored))||!accept(f.redraw(f.user,owner->id)))return false;child_result=frame.capture_any?0:1;}
    --depth;continue;
   }
   if(++frame.visited>s.link_count)return fail(Status::Cycle);
   auto* current=link(frame.cursor);if(!current)return false;auto* child=widget(current->widget);if(!child)return false;
   if(!ntgui_hit::eligible(child->eligibility,e.type))continue;
   if(child->composite){
    std::int64_t value=0;const Id child_id=child->id;if(!hit(child_id,frame.translation,e.pointer,value))return false;
    if(frame.pointer&&!frame.capture_any&&!value)continue;
    frame.phase=1;if(!push(child_id,frame.translation))return false;continue;
   }
   if(frame.pointer){
    const ntgui_hit::Services leaf{lh,lic,lc,lr,lrd,lro,ll,le};ntgui_hit::Output out;
    if(ntgui_hit::dispatch_leaf(owner->focus,leaf,this,owner->id,child->id,e,frame.translation,frame.capture_any,out)!=ntgui_hit::Status::Ok){if(s.state->status==Status::Ok)fail(Status::LeafFailure);return false;}
    if(!out.result)continue;
    if(out.hit&&!focus(frame))return false;
    child_result=1;--depth;continue;
   }
   if(!child->non_pointer)continue;
   std::int64_t value=0;if(!accept(f.leaf_event(f.user,child->id,e,frame.translation,value)))return false;
   if(value){child_result=1;--depth;}
  }
  result=child_result;return true;
 }
};
}
Status dispatch(Storage& storage,const Services& services,Id composite,const Event& event,Point incoming,std::int64_t& result) noexcept {
 if(!valid(storage))return Status::InvalidStorage;
 if(!outside(storage,&storage,sizeof(Storage))||!outside(storage,&services,sizeof(Services))||!outside(storage,&event,sizeof(Event))||!outside(storage,&result,sizeof(result)))return Status::InvalidStorage;
 auto& state=*storage.state;if(state.status!=Status::Ok)return state.status;
 if(state.busy){state.status=Status::Reentrant;return state.status;}
 if(!services.redraw||!services.capture_notify||!services.release_notify||!services.leaf_event||!services.base_event){state.status=Status::InvalidService;return state.status;}
 state.busy=true;Guard guard{state};Engine engine(storage,services,event);std::int64_t value=0;
 if(engine.run(composite,incoming,value))result=value;
 return state.status;
}
Status pop(Storage& storage,const Record*& record) noexcept {
 if(!valid(storage))return Status::InvalidStorage;
 if(!outside(storage,&storage,sizeof(Storage))||!outside(storage,&record,sizeof(record)))return Status::InvalidStorage;
 auto& state=*storage.state;if(state.status!=Status::Ok)return state.status;
 if(state.busy){state.status=Status::Reentrant;return state.status;}
 auto& q=*storage.queue;record=nullptr;if(q.count){record=&q.records[q.head];q.head=(q.head+1u)%100u;--q.count;}return Status::Ok;
}
}
