#include "links.hpp"
namespace eqoa::ntgui_links { namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn) noexcept {if(!an||!bn)return false;auto x=std::uintptr_t(a),y=std::uintptr_t(b);return x<=y?y-x<an:x-y<bn;}
Status fail(Storage&s,Status e) noexcept {if(s.state&&s.state->status==Status::Ok)s.state->status=e;return s.state?s.state->status:e;}
bool alias(Storage&s,const void*p,std::size_t n) noexcept {return overlap(p,n,&s,sizeof s)||overlap(p,n,s.state,sizeof(State))||overlap(p,n,s.nodes,std::size_t(s.count)*sizeof(Node))||overlap(p,n,s.parents,std::size_t(s.parent_count)*sizeof(Parent));}
bool valid(Storage&s) noexcept {
 if(!s.state)return false;
 if(s.state->status!=Status::Ok)return false;
 if(s.count>4096||s.parent_count>4096||(s.count&&!s.nodes)||(s.parent_count&&!s.parents)){fail(s,Status::InvalidStorage);return false;}
 const void*p[]={&s,s.state,s.nodes,s.parents};std::size_t n[]={sizeof s,sizeof(State),std::size_t(s.count)*sizeof(Node),std::size_t(s.parent_count)*sizeof(Parent)};
 for(unsigned i=0;i<4;++i)for(unsigned j=i+1;j<4;++j)if(overlap(p[i],n[i],p[j],n[j])){fail(s,Status::InvalidStorage);return false;}
 for(Word i=0;i<s.count;++i)if(!s.nodes[i].id||(i&&s.nodes[i-1].id>=s.nodes[i].id)){fail(s,Status::InvalidId);return false;}
 for(Word i=0;i<s.parent_count;++i)if(!s.parents[i].id||(i&&s.parents[i-1].id>=s.parents[i].id)){fail(s,Status::InvalidId);return false;}
 return true;
}
bool begin(Storage&s) noexcept {if(!valid(s))return false;if(s.state->busy){fail(s,Status::Reentrant);return false;}s.state->busy=true;return true;}
Status end(Storage&s) noexcept {s.state->busy=false;return s.state->status;}
bool step(Storage&s) noexcept {if(!s.state->remaining){fail(s,Status::BudgetExceeded);return false;}--s.state->remaining;return true;}
Node* find(Storage&s,Id id,bool live=true) noexcept {Word lo=0,hi=s.count;while(lo<hi){Word m=lo+(hi-lo)/2;if(s.nodes[m].id<id)lo=m+1;else hi=m;}if(lo==s.count||s.nodes[lo].id!=id){fail(s,Status::InvalidId);return nullptr;}auto*n=s.nodes+lo;if(live&&!n->live){fail(s,Status::InvalidList);return nullptr;}return n;}
Parent* parent(Storage&s,Id id) noexcept {for(Word i=0;i<s.parent_count;++i)if(s.parents[i].id==id)return s.parents+i;fail(s,Status::InvalidId);return nullptr;}
Node* sentinel(Storage&s,Parent*p) noexcept {if(!p)return nullptr;auto*n=find(s,p->sentinel);if(n&&!n->sentinel){fail(s,Status::InvalidList);return nullptr;}return n;}
bool resources(Storage&s,const Services&v) noexcept {if(alias(s,&v,sizeof v)){fail(s,Status::InvalidStorage);return false;}return true;}
bool output(Storage&s,const Services&v,Word&r) noexcept {if(alias(s,&r,sizeof r)||overlap(&r,sizeof r,&v,sizeof v)){fail(s,Status::AliasedOutput);return false;}return true;}
Id insert(Storage&s,const Services&v,Id widget,Node*b) noexcept {
 if(!step(s))return 0;
 if(!v.allocate){fail(s,Status::InvalidService);return 0;}
 //15268c captures predecessor before the real allocator callback.
 auto*prev=find(s,b->words[3]);if(!prev)return 0;
 if(prev->words[2]!=b->id){fail(s,Status::InvalidList);return 0;}
 Id id=0;if(!v.allocate(v.user,32,id)){fail(s,Status::ServiceFailure);return 0;}if(!id)return 0;
 auto*n=find(s,id,false);if(!n)return 0;if(n->live||n->sentinel){fail(s,Status::ResourceConflict);return 0;}n->live=true;
 //A successful real allocation remains owned even if a rejected callback
 //reentry latched an error. Preserve that resource without linking it.
 if(s.state->status!=Status::Ok)return 0;
 n->words[2]=b->id;n->words[3]=prev->id;n->words[4]=widget;b->words[3]=id;n->words[0]=1;prev->words[2]=id;return id;
}
bool erase(Storage&s,const Services&v,Node*n) noexcept {
 if(!step(s))return false;
 if(!v.release){fail(s,Status::InvalidService);return false;}if(n->sentinel){fail(s,Status::ResourceConflict);return false;}
 auto*prev=find(s,n->words[3]);auto*next=find(s,n->words[2]);if(!prev||!next)return false;
 if(prev->words[2]!=n->id||next->words[3]!=n->id){fail(s,Status::InvalidList);return false;}
 prev->words[2]=next->id;next->words[3]=prev->id;
 if(!v.release(v.user,n->id)){fail(s,Status::ServiceFailure);return false;}n->live=false;
 //Release success is a real effect even when its callback latched a fault.
 return s.state->status==Status::Ok;
}
bool move(Storage&s,Node*b,Node*n) noexcept {
 if(!step(s))return false;
 if(n->sentinel){fail(s,Status::ResourceConflict);return false;}
 auto*next=find(s,n->words[2]);auto*prev=find(s,n->words[3]);auto*destprev=find(s,b->words[3]);if(!next||!prev||!destprev)return false;
 if(prev->words[2]!=n->id||next->words[3]!=n->id||destprev->words[2]!=b->id){fail(s,Status::InvalidList);return false;}
 //Read live destination predecessor AFTER unlinking, including adjacent case.
 next->words[3]=n->words[3];prev->words[2]=next->id;
 destprev=find(s,b->words[3]);if(!destprev)return false;destprev->words[2]=n->id;Word saved=b->words[3];n->words[2]=b->id;n->words[3]=saved;b->words[3]=n->id;return true;
}
Node* child(Storage&s,Node*head,Id widget) noexcept {Id id=head->words[2];while(id!=head->id){if(!step(s))return nullptr;auto*n=find(s,id);if(!n)return nullptr;if(n->sentinel){fail(s,Status::InvalidList);return nullptr;}if(n->words[4]==widget)return n;id=n->words[2];}return nullptr;}
}
Status initialize(Storage&s,Id id) noexcept {if(!begin(s))return s.state?s.state->status:Status::InvalidStorage;auto*n=find(s,id);if(n&&!n->sentinel)fail(s,Status::ResourceConflict);else if(n&&step(s)){n->words[0]=0;n->words[3]=id;n->words[2]=id;n->words[4]=0;}return end(s);}
Status insert_before(Storage&s,const Services&v,Id widget,Id before,Id&r) noexcept {if(!valid(s))return s.state?s.state->status:Status::InvalidStorage;if(!resources(s,v)||!output(s,v,r)||!begin(s))return s.state->status;auto*b=find(s,before);Id id=b?insert(s,v,widget,b):0;if(s.state->status==Status::Ok)r=id;return end(s);}
Status erase_node(Storage&s,const Services&v,Id id) noexcept {if(!valid(s))return s.state?s.state->status:Status::InvalidStorage;if(!resources(s,v)||!begin(s))return s.state->status;auto*n=find(s,id);if(n)erase(s,v,n);return end(s);}
Status move_before(Storage&s,Id before,Id id) noexcept {if(!begin(s))return s.state?s.state->status:Status::InvalidStorage;auto*b=find(s,before);auto*n=find(s,id);if(b&&n)move(s,b,n);return end(s);}
Status add_child(Storage&s,const Services&v,Id p,Id widget,Word&r) noexcept {if(!valid(s))return s.state?s.state->status:Status::InvalidStorage;if(!resources(s,v)||!output(s,v,r)||!begin(s))return s.state->status;auto*h=sentinel(s,parent(s,p));Id id=0;if(h&&widget){auto*b=find(s,h->words[2]);if(b)id=insert(s,v,widget,b);if(id)++h->words[5];}if(s.state->status==Status::Ok)r=id?1:0;return end(s);}
Status remove_child(Storage&s,const Services&v,Id p,Id widget) noexcept {if(!valid(s))return s.state?s.state->status:Status::InvalidStorage;if(!resources(s,v)||!begin(s))return s.state->status;auto*o=parent(s,p);auto*h=sentinel(s,o);if(h){if(o->selected==widget)o->selected=0;auto*n=child(s,h,widget);if(n&&erase(s,v,n))--h->words[5];}return end(s);}
Status tail_child(Storage&s,Id p,Id widget) noexcept {if(!begin(s))return s.state?s.state->status:Status::InvalidStorage;auto*h=sentinel(s,parent(s,p));if(h){auto*n=child(s,h,widget);if(n)move(s,h,n);}return end(s);}
}
