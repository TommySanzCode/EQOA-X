#include "geometry.hpp"
#include <cstdio>
#include <cstring>
#include <cstdlib>
using namespace eqoa::ntgui_live_geometry;
constexpr std::size_t IMAGE=0xa000+0x1000+0x100;
struct Input {Word entry,object,a,b,mode;std::uint8_t bytes[IMAGE];};
struct Output {Word status,result,calls,trace[13];std::uint8_t bytes[IMAGE];};
struct Callback {Output* out;Word mode;};
static std::size_t offset(Id a){const std::size_t off=a>=0x502e00?a-0x502e00+0xb000:a>=0x30000?a-0x30000+0xa000:a-0x10000;if(off>IMAGE-4)std::abort();return off;}
static Word get(Output& o,Id a){Word v=0;std::memcpy(&v,o.bytes+offset(a),4);return v;}
static void put(Output& o,Id a,Word v){std::memcpy(o.bytes+offset(a),&v,4);}
static bool notify(void* u,Id method,Id parent,Id child){
 auto& cb=*static_cast<Callback*>(u);auto& o=*cb.out;++o.calls;
 Word t[]={method,parent,child,get(o,child+0x5a0),get(o,child+0x5a4),get(o,child+0x5ac),get(o,child+0x5b0),get(o,child+0x5d4),get(o,child+0x98),get(o,child+0x54),get(o,0x502efc),get(o,parent+0x4c),get(o,child+0x50)};
 std::memcpy(o.trace,t,sizeof(t));
 if(cb.mode==2){put(o,child+0x5a4,0xfffffedc);put(o,0x502efc,0x87654321);}
 if(cb.mode==3){put(o,child+0x50,0x16000);put(o,child+0x54,0);put(o,0x502efc,0xffffffff);}
 if(cb.mode==4)put(o,child+0x54,0x16000);
 return true;
}
int main(int argc,char**argv){
 if(argc!=3)return 2;auto*in=std::fopen(argv[1],"rb");auto*out=std::fopen(argv[2],"wb");if(!in||!out)return 3;
 static Input input;static Output output;
 while(std::fread(&input,1,sizeof(input),in)==sizeof(input)){
  std::memset(&output,0,sizeof(output));std::memcpy(output.bytes,input.bytes,IMAGE);
  Region regions[]={{0x10000,output.bytes,0xa000},{0x30000,output.bytes+0xa000,0x1000},{0x502e00,output.bytes+0xb000,0x100}};
  World world{regions,3};State state;Result result;Callback cb{&output,input.mode};Services services{&cb,notify};
  output.status=static_cast<Word>(run(state,world,services,input.entry,input.object,input.a,input.b,result));output.result=result.value;
  if(std::fwrite(&output,1,sizeof(output),out)!=sizeof(output))return 4;
 }
 const bool bad=std::ferror(in)||std::ferror(out);std::fclose(in);if(std::fclose(out))return 5;return bad?6:0;
}
