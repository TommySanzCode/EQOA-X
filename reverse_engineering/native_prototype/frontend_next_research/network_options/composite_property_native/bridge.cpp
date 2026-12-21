#include "properties.hpp"
#include <cstdio>
#include <cstring>
#include <cstdlib>
using namespace eqoa::ntgui_composite_property;
constexpr Word BASE=0x2100000,CLASS=0x2400000;constexpr std::size_t ARENA=0x3000,CLASSES=0x400;
struct Input {Word live,desired,previous,mode,fail_at;unsigned char arena[ARENA],classes[CLASSES];};
struct Output {Word status,failed_at,core_status,calls;std::uint64_t result;Word trace[16][8];unsigned char arena[ARENA],classes[CLASSES];};
struct Context {const Input*input;Output*out;};
static Word read(const unsigned char*p,unsigned off){Word v;std::memcpy(&v,p+off,4);return v;}
static void put(unsigned char*p,unsigned off,Word value){std::memcpy(p+off,&value,4);}
static unsigned slot(Id method){if(method==0x150ad0||method==0x15018c)return 0;constexpr Word slots[]={0x84,0x8c,0xa4,0xdc,0x130,0x12c};unsigned index=(method-0x3000000)%0x1000/0x100;if(index>=6)std::abort();return slots[index];}
static bool resolve(void*u,Object o,Word off,Id&method){auto&c=*static_cast<Context*>(u);const auto cls=read(o.data,0x4c);if(cls<CLASS||cls-CLASS>CLASSES-0x140||off>=0x140)return false;method=read(c.out->classes,cls-CLASS+off);return true;}
static bool invoke(void*u,Id method,Object live,const Arguments&args){auto&c=*static_cast<Context*>(u);auto&o=*c.out;const auto&in=*c.input;if(o.calls>=16)return false;Word off=slot(method),*t=o.trace[o.calls++];t[0]=method;t[1]=off;t[2]=live.id;t[3]=args.count;for(unsigned i=0;i<args.count;++i){t[4+i*2]=Word(args.value[i]);t[5+i*2]=Word(args.value[i]>>32);}
 if(in.mode==1&&o.calls==1){std::memcpy(o.arena+in.desired+0x5a0,o.arena+in.previous+0x5a0,8);put(o.arena,in.desired+0x5ac,read(o.arena,in.previous+0x5ac));put(o.arena,in.desired+0x5b0,read(o.arena,in.previous+0x5b0));}
 if(in.mode==2&&o.calls==1)put(live.data,0x4c,CLASS+0x200);
 if(in.mode==3&&o.calls==2)put(o.arena,in.desired+0x86c,0x76543210);
 if(in.mode==4&&method==0x150ad0)put(o.arena,in.desired+0x86c,read(o.arena,in.previous+0x86c));
 if(in.mode==5&&off==0x130)put(o.arena,in.desired+0x86c,0x9e3779b9);
 if(in.mode==5&&off==0x12c)put(o.arena,in.previous+0x86c,0x9e3779b9);
 if(in.mode==6&&off==0x84){put(live.data,0x5a0,Word(args.value[0]));put(live.data,0x5a4,Word(args.value[1]));}
 return !in.fail_at||o.calls!=in.fail_at;
}
int main(int argc,char**argv){if(argc!=3)return 2;auto*in=std::fopen(argv[1],"rb");auto*out=std::fopen(argv[2],"wb");if(!in||!out)return 3;static Input input;static Output output;
 while(std::fread(&input,1,sizeof input,in)==sizeof input){std::memset(&output,0,sizeof output);std::memcpy(output.arena,input.arena,ARENA);std::memcpy(output.classes,input.classes,CLASSES);State state;Result result{0x1122334455667788ull};Context context{&input,&output};Services services{&context,0x14e7f8,resolve,invoke};
  output.status=Word(notify(state,services,{BASE+input.live,output.arena+input.live,0x1000},{BASE+input.desired,output.arena+input.desired,0x1000},{BASE+input.previous,output.arena+input.previous,0x1000},result));output.failed_at=state.failed_at;output.core_status=state.core_status;output.result=result.value;
  if(std::fwrite(&output,1,sizeof output,out)!=sizeof output)return 4;
 }bool bad=std::ferror(in)||std::ferror(out);std::fclose(in);if(std::fclose(out))return 5;return bad?6:0;
}
