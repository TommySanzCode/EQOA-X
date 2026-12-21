#include "frame.hpp"
#include <cstring>
namespace eqoa::ntgui_root_frame {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n;}
bool owned(State&s,const World&w,const Services&a){
 if(!w.regions||!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region)))return false;
 const void*p[]={&s,&w,&a,w.regions};const std::size_t n[]={sizeof s,sizeof w,sizeof a,w.count*sizeof(Region)};
 for(unsigned i=0;i<4;++i)for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;
 for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(!span(r.data,r.bytes)||r.bytes>1048576||!r.address||(r.address&3)||r.address>=0x80000000u||r.bytes>0x80000000u-r.address)return false;
  for(unsigned k=0;k<4;++k)if(overlap(r.data,r.bytes,p[k],n[k]))return false;
  for(std::size_t j=0;j<i;++j){const auto&q=w.regions[j];if(overlap(r.data,r.bytes,q.data,q.bytes)||(r.address<=q.address?q.address-r.address<r.bytes:r.address-q.address<q.bytes))return false;}
 }return true;
}
struct Work {
 State&s;const World&w;const Services&a;
 bool okay()const{return s.status==Status::Ok;}
 bool fail(Status status,Word entry){if(okay()){s.status=status;s.failed_at=entry;}return false;}
 std::uint8_t*field(Id at,std::size_t bytes){if(!okay())return nullptr;if((at&(bytes-1))||at>0x7fffffffu||bytes>0x80000000u-at){fail(Status::UnmappedField,at);return nullptr;}
  for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&bytes<=r.bytes-(at-r.address))return r.data+at-r.address;}fail(Status::UnmappedField,at);return nullptr;
 }
 template<class T>T read(Id at){T value=0;if(auto*p=field(at,sizeof value))std::memcpy(&value,p,sizeof value);return value;}
 template<class T>bool write(Id at,T value){if(auto*p=field(at,sizeof value)){std::memcpy(p,&value,sizeof value);return true;}return false;}
 bool invoke(Word entry,Id object,const Word*args=nullptr,std::size_t count=0){if(!okay())return false;if(!entry||!a.invoke)return fail(Status::MissingService,entry);if(!a.invoke(a.user,entry,object,args,count))return fail(Status::ServiceFailure,entry);if(!okay())return false;++s.completed_services;return true;}
 bool maintain(Id root){const Id end=root+0x9b4;Id node=read<Word>(end);unsigned steps=0;if(!okay())return false;
  while(node!=end){if(++steps>256)return fail(Status::TraversalLimit,0x14f5b4);
   const Id widget=read<Word>(node+8);const Word deleting=read<Word>(widget+0xac);const Id next=read<Word>(node);if(!okay())return false;
   if(deleting){const Word deferred=read<Word>(widget+0xb4);if(!okay())return false;if(!deferred){const Word marked=read<Word>(widget+0xb0);if(!okay())return false;
    if(!marked){if(!write<Word>(widget+0xb0,1))return false;}
    else {const Word previous=read<Word>(node+4);if(!write<Word>(next+4,previous))return false;const Word livePrevious=read<Word>(node+4),liveNext=read<Word>(node);if(!write<Word>(livePrevious,liveNext)||!invoke(0x11b728,node))return false;const Word owner=root;if(!invoke(0x14b628,widget,&owner,1))return false;}
   }}node=next;
  }return true;
 }
 bool position(Id root,bool alternate){const Id head=read<Word>(root+0x9b0);if(!okay()||!head)return okay();
  const Word bias=read<Word>(root+0x5d4);Word x=0,y=0;if(!alternate){x=read<Word>(root+0x5a0);y=read<Word>(root+0x5a4);}const Word dx=read<Word>(root+0x998),dy=read<Word>(root+0x99c);if(!okay())return false;
  const Word payload[]={4,x+bias+dx,y+bias+dy};if(!a.callbacks)return fail(Status::MissingService,0x151524);if(!a.callbacks(a.user,head,root,payload))return fail(Status::ServiceFailure,0x151524);if(!okay())return false;++s.completed_services;return true;
 }
 bool draw(Id root,bool alternate){if(!maintain(root)||!invoke(0x14f668,root))return false;
  if(alternate){const Word method=read<Word>(0x1c2d80);return okay()&&invoke(method,root)&&position(root,true);}
  const Word shown=read<Word>(root+0xa4);if(!okay())return false;
  if(shown){const Word remaining=read<Word>(root+0x994);if(!okay())return false;
   if(!remaining){if(!write<Word>(root+0x990,0))return false;}
   else {const Word active=read<Word>(root+0x990);if(!write<Word>(root+0x994,remaining-1))return false;if(active){const Word bank=read<Word>(root+0x4ec);if(!okay())return false;if(bank>1)return fail(Status::UnsupportedBank,0x14f3d0);const auto value=read<std::uint64_t>(root+0x988);if(!write<std::uint64_t>(root+bank*0x50+0x910,value))return false;}}
   const Word special=read<Word>(root+0x980);if(!okay())return false;if(special){const Word bank=read<Word>(root+0x4ec);if(!okay())return false;if(bank>1)return fail(Status::UnsupportedBank,0x171828);if(!invoke(0x171828,root+bank*0x50+0x8e0))return false;}
   const Word method=read<Word>(0x1c2d7c);if(!okay()||!invoke(method,root))return false;
  }return position(root,false);
 }
};
}
Status run(State&s,const World&w,const Services&a,Word entry,Id root) noexcept {
 if(!owned(s,w,a))return Status::InvalidOwnership;if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=entry;}return s.status;}if(s.status!=Status::Ok)return s.status;
 if(entry!=0x14f3d0&&entry!=0x14f4c4&&entry!=0x14f5b4){s.status=Status::UnknownEntry;s.failed_at=entry;return s.status;}
 s.busy=true;Work work{s,w,a};if(entry==0x14f5b4)work.maintain(root);else work.draw(root,entry==0x14f4c4);s.busy=false;return s.status;
}
}
