#include "root.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_root;
constexpr std::size_t IMAGE=0x6000+0x800+0x100;
struct Input {Word entry,object,mode,index_id;std::uint8_t index[208],bytes[IMAGE];};
struct Output {Word status,failed_at,geometry_status,calls,heads[2];std::uint8_t index[208],bytes[IMAGE];};
struct Callback {Output*out;Word mode;Id object;};
static bool release(void*u,Id head){auto&c=*static_cast<Callback*>(u);auto&o=*c.out;if(o.calls>=2)return false;o.heads[o.calls++]=head;
 if(c.mode==1&&o.calls==1){Word next=0x3123456;std::memcpy(o.bytes+c.object-0x2100000+0x9b0,&next,4);}return true;
}
int main(int argc,char**argv){
 if(argc!=3)return 2;auto*in=std::fopen(argv[1],"rb");auto*out=std::fopen(argv[2],"wb");if(!in||!out)return 3;
 static Input input;static Output output;
 while(std::fread(&input,1,sizeof input,in)==sizeof input){
  std::memset(&output,0,sizeof output);std::memcpy(output.bytes,input.bytes,IMAGE);
  Region regions[]={{0x2100000,output.bytes,0x6000},{0x1c2800,output.bytes+0x6000,0x800},{0x502e00,output.bytes+0x6800,0x100}};
  World world{regions,3};State state;Callback cb{&output,input.mode,input.object};Services services{&cb,release};eqoa::ntgui_packets::Index index;
  index.id=input.index_id;std::memcpy(index.bytes,input.index,208);
  output.status=static_cast<Word>(run(state,world,services,index,input.entry,input.object));output.failed_at=state.failed_at;output.geometry_status=state.geometry_status;
  std::memcpy(output.index,index.bytes,208);if(std::fwrite(&output,1,sizeof output,out)!=sizeof output)return 4;
 }
 bool bad=std::ferror(in)||std::ferror(out);std::fclose(in);if(std::fclose(out))return 5;return bad?6:0;
}
