#include "layout.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <vector>
namespace l=eqoa::ntgui_label_layout;namespace d=eqoa::ntgui_text_draw;
unsigned cases=0,checks=0;
void check(bool b){++checks;if(!b){std::fprintf(stderr,"check %u case %u failed\n",checks,cases);std::abort();}}
struct Host {
 alignas(16) std::array<unsigned char,2528> object{};
 l::State state;d::State cache;l::Result result{0xa5a5a5a5,0x5a5a5a5a};l::Services svc;
 unsigned char body[16]={'A','B',0};l::Bytes font;unsigned calls=0,mode=0;
 Host(l::Bytes f):font(f){svc={this,base,resize};put(0x924,0x2530000);put(0x5ac,5120);put(0x5b0,448);put(0x9b8,0x3f2e147a);put(0x9d0,1);put(0x9b4,1);put(0x98,2);put(0x930,192);put(0x910,0x55555555);}
 void put(unsigned off,unsigned v){std::memcpy(object.data()+off,&v,4);}unsigned get(unsigned off){unsigned v;std::memcpy(&v,object.data()+off,4);return v;}
 l::Object obj(){return{0x2550000,object.data(),object.size()};}l::Text text(){return{0x2530000,{body,sizeof body}};}
 l::Status run(unsigned entry=0x154988){return l::run(state,svc,entry,obj(),font,text(),cache,result);}
 static bool base(void*p,l::Object){auto&h=*static_cast<Host*>(p);++h.calls;h.put(0x98,0);if(h.mode==2)h.run();return h.mode!=1;}
 static bool resize(void*p,l::Object,std::int32_t w,std::int32_t height){auto&h=*static_cast<Host*>(p);++h.calls;h.put(0x5ac,unsigned(w));h.put(0x5b0,unsigned(height));if(h.mode==2)h.run();return h.mode!=1;}
};
int main(int argc,char**argv){check(argc==2);std::ifstream file(argv[1],std::ios::binary);std::vector<unsigned char>font((std::istreambuf_iterator<char>(file)),{});check(font.size()>0x10000);l::Bytes fb{font.data(),font.size()};
 {++cases;Host h(fb);check(h.run()==l::Status::Ok);check(h.get(0x910)!=0x55555555);check(!h.state.busy);}
 for(unsigned entry:{0x154988u,0x154684u,0x15439cu}){++cases;Host h({});h.put(0x924,0);check(h.run(entry)==l::Status::Ok);check(h.get(0x910)==0x55555555);check(h.calls==(entry==0x154988?0u:1u));}
 {++cases;Host h({});h.put(0x98,0);h.put(0x97c,0x80000000);h.svc.inherited_layout=nullptr;check(h.run(0x15439c)==l::Status::Ok);check(h.result.has_value==1&&h.result.value==0x80000000&&h.calls==0);}
 for(unsigned mode:{0u,1u,2u}){++cases;Host h(fb);h.mode=mode;if(!mode)h.svc.inherited_layout=nullptr;auto before=h.object;auto r=h.run(0x154684);check(r==(mode==2?l::Status::Reentrant:mode==1?l::Status::ServiceFailure:l::Status::MissingService));check(h.get(0x910)==0x55555555&&h.result.has_value==0xa5a5a5a5&&!h.state.busy);if(!mode)check(h.object==before);else check(h.get(0x98)==0);unsigned calls=h.calls;check(h.run()==r&&h.calls==calls);}
 for(unsigned mode:{0u,1u,2u}){++cases;Host h(fb);h.put(0x9b4,0);h.mode=mode;if(!mode)h.svc.resize=nullptr;auto r=h.run();check(r==(mode==2?l::Status::Reentrant:mode==1?l::Status::ServiceFailure:l::Status::MissingService));check(h.get(0x910)!=0x55555555&&h.result.has_value==0xa5a5a5a5&&!h.state.busy);check(h.get(0x92c)==0x7fffffff);}
 {++cases;Host h(fb);h.put(0x924,123);check(h.run(0x154684)==l::Status::TextBinding);check(h.get(0x98)==0&&h.calls==1&&h.get(0x910)==0x55555555);}
 for(unsigned scale:{0x7fc00000u,0x7f800000u,0xbf800000u,0x40a00000u}){++cases;Host h(fb);h.put(0x9b8,scale);auto before=h.object;auto cache=h.cache;check(h.run()==l::Status::MeasurementBoundary);check(h.object==before&&std::memcmp(&cache,&h.cache,sizeof cache)==0);}
 {++cases;Host h(fb);std::memset(h.body,'A',sizeof h.body);auto before=h.object;check(h.run()==l::Status::MeasurementBoundary&&h.object==before);}
 {++cases;Host h(fb);h.body[0]=0xf4;h.body[1]=0x8f;h.body[2]=0xbf;h.body[3]=0xbf;h.body[4]=0;h.put(0x5ac,0xffffffff);check(h.run()==l::Status::TruncationBoundary);check(h.get(0x910)!=0x55555555&&h.result.has_value==0xa5a5a5a5);}
 for(unsigned off:{0x5a0u,0x5a4u,0x5acu,0x5b0u,0x5d4u,0x8d4u,0x98cu,0x990u,0x994u,0x998u,0x99cu,0x9a0u})for(unsigned value:{1048577u,0xffefffffu}){++cases;Host h(fb);h.put(off,value);auto before=h.object;check(h.run()==l::Status::LayoutBoundary&&h.object==before);}
 // Each mutable region against every later mutable or borrowed region.
 // Ref aliases are never dereferenced: the adapter rejects before effects.
 for(unsigned i=0;i<4;++i)for(unsigned j=i+1;j<7;++j){++cases;Host h(fb);l::State*state=&h.state;d::State*cache=&h.cache;l::Result*result=&h.result;l::Object object=h.obj();const l::Services*svc=&h.svc;l::Bytes f=fb;l::Text text=h.text();
  void*ptr[]={state,cache,result,object.data,const_cast<l::Services*>(svc),const_cast<unsigned char*>(f.data),const_cast<unsigned char*>(text.bytes.data)};
  // Alias the later input to the earlier mutable object, keeping State live.
  if(j==1)cache=reinterpret_cast<d::State*>(ptr[i]);else if(j==2)result=reinterpret_cast<l::Result*>(ptr[i]);else if(j==3)object.data=static_cast<unsigned char*>(ptr[i]);else if(j==4)svc=reinterpret_cast<l::Services*>(ptr[i]);else if(j==5)f={static_cast<unsigned char*>(ptr[i]),1};else text.bytes={static_cast<unsigned char*>(ptr[i]),1};
  std::array<unsigned char,sizeof(Host)>before;std::memcpy(before.data(),&h,sizeof h);check(l::run(*state,*svc,0x154988,object,f,text,*cache,*result)==l::Status::InvalidOwnedInput);check(std::memcmp(before.data(),&h,sizeof h)==0);
 }
 for(unsigned n:{0u,1u,2527u}){++cases;Host h(fb);auto o=h.obj();o.bytes=n;auto before=h.object;check(l::run(h.state,h.svc,0x154988,o,fb,h.text(),h.cache,h.result)==l::Status::InvalidOwnedInput);check(h.object==before&&h.state.status==l::Status::Ok);}
 {++cases;Host h(fb);check(h.run(0)==l::Status::UnknownEntry);check(!h.state.busy&&h.calls==0);}
 std::printf("{\"status\":\"passed\",\"cases\":%u,\"checks\":%u}\n",cases,checks);
}
