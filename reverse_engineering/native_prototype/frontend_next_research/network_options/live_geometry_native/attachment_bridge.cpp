#include "geometry.hpp"
#include "../hierarchy_links_native/links.hpp"
#include <cstdio>
#include <cstring>
#include <cstdlib>
using namespace eqoa::ntgui_live_geometry;
namespace links=eqoa::ntgui_links;
constexpr std::size_t IMAGE=0xb100;
struct Input {Word entry,object,a,b,mode;std::uint8_t bytes[IMAGE];};
struct Output {Word status,result,calls,linkstatus,trace[8][12];std::uint8_t bytes[IMAGE];};
struct Callback {Output* out;Word mode;};
static std::size_t offset(Id a){const std::size_t off=a>=0x502e00?a-0x502e00+0xb000:a>=0x30000?a-0x30000+0xa000:a-0x10000;if(off>IMAGE-4)std::abort();return off;}
static Word get(Output& o,Id a){Word v=0;std::memcpy(&v,o.bytes+offset(a),4);return v;}
static void put(Output& o,Id a,Word v){std::memcpy(o.bytes+offset(a),&v,4);}
static void trace(Callback& cb,Id method,Id object,const Word*args,std::size_t count){
 auto&o=*cb.out;if(o.calls==8||count>4)std::abort();Word*t=o.trace[o.calls++];t[0]=method;t[1]=object;t[2]=Word(count);
 for(std::size_t i=0;i<count;++i)t[3+i]=args[i];
 t[7]=get(o,0x1004c);t[8]=get(o,0x10098);t[9]=get(o,0x502efc);t[10]=get(o,0x12854);t[11]=get(o,0x12054);
}
static bool allocate(void*u,Word bytes,Id& id){auto&cb=*static_cast<Callback*>(u);trace(cb,0x11b6f0,bytes,nullptr,0);id=cb.mode==5?0:0x18000;return true;}
static bool insert(void*u,Id parent,Id child,Word&result){
 auto&cb=*static_cast<Callback*>(u);auto&o=*cb.out;
 links::Node nodes[2];nodes[0].id=parent+0x840;nodes[0].live=true;nodes[0].sentinel=true;nodes[1].id=0x18000;
 for(auto& n:nodes)std::memcpy(n.words,o.bytes+offset(n.id),32);
 links::Parent p{parent,parent+0x840,get(o,parent+0x864)};links::State state{links::Status::Ok,false,128};links::Storage storage{nodes,2,&p,1,&state};links::Services services{&cb,allocate,nullptr};
 const auto status=links::add_child(storage,services,parent,child,result);o.linkstatus=Word(status);
 for(auto& n:nodes)std::memcpy(o.bytes+offset(n.id),n.words,32);
 put(o,parent+0x864,p.selected);return status==links::Status::Ok;
}
static bool invoke(void*u,Id method,Id object,const Word*args,std::size_t count){
 auto&cb=*static_cast<Callback*>(u);auto&o=*cb.out;trace(cb,method,object,args,count);
 const bool context=method==0x703000||method==0x703004;
 if(cb.mode==2&&context)put(o,(method==0x703004?args[0]:object)+0x4c,0x30800);
 if(cb.mode==3&&(method==0x703008||method==0x703010)){put(o,object+0x4c,0x30800);put(o,0x502efc,0xfefefefe);}
 if(cb.mode==4&&(method==0x70300c||method==0x703014))put(o,0x12054,0x16000);
 if(cb.mode==6&&context)put(o,0x18008,0x12840);
 return true;
}
int main(int argc,char**argv){
 if(argc!=3)return 2;auto*in=std::fopen(argv[1],"rb");auto*out=std::fopen(argv[2],"wb");if(!in||!out)return 3;
 static Input input;static Output output;
 while(std::fread(&input,1,sizeof(input),in)==sizeof(input)){
  std::memset(&output,0,sizeof(output));std::memcpy(output.bytes,input.bytes,IMAGE);
  Region regions[]={{0x10000,output.bytes,0xa000},{0x30000,output.bytes+0xa000,0x1000},{0x502e00,output.bytes+0xb000,0x100}};
  World world{regions,3};State state;Result result;Callback cb{&output,input.mode};Services services{&cb,nullptr,insert,invoke};
  output.status=Word(run(state,world,services,input.entry,input.object,input.a,input.b,result));output.result=result.value;
  if(std::fwrite(&output,1,sizeof(output),out)!=sizeof(output))return 4;
 }
 const bool bad=std::ferror(in)||std::ferror(out);std::fclose(in);if(std::fclose(out))return 5;return bad?6:0;
}
