#include "loader.hpp"
#include <array>
#include <vector>
#include <cstdio>
#include <fcntl.h>
#include <io.h>
using namespace eqoa_netcnf_loader;
struct Context {Word h[8]{},calls=0,classes=0,digest=2166136261u,statements=0;std::vector<std::array<Word,4>> events;std::vector<std::uint8_t> file;Environment* env=nullptr;Workspace* workspace=nullptr;};
bool event(Context&c,Word id,Word a=0,Word b=0,Word d=0){c.events.push_back({id,a,b,d});return ++c.calls!=c.h[5];}
bool resolve(void*p,Environment&e,Word path,Word&result){auto&c=*static_cast<Context*>(p);if(!event(c,0,e.address,path))return false;result=c.h[7];return true;}
bool read(void*p,Reader reader,Word path,Read&out){auto&c=*static_cast<Context*>(p);if(!event(c,reader==Reader::Plain?1:2,path))return false;out={c.h[3],0x540000,c.file.data(),c.file.size()};if(c.h[6]&16)out.data=c.env->bytes;if(c.h[6]&32)out.capacity=0;if(c.h[6]&64)out.data=nullptr;return true;}
bool diagnostic(void*p,Diagnostic kind,Word a,Word b){return event(*static_cast<Context*>(p),16+Word(kind),a,b);}
bool classification(void*p,int ch,Word&result){auto&c=*static_cast<Context*>(p);++c.classes;c.digest=(c.digest^Word(ch))*16777619u;if(c.h[6]&128)return false;result=ch==9||ch==10||ch==11||ch==12||ch==13||ch==32?8:0;return true;}
bool statement(void*p,Environment&e,Word callback,Word arg,Word&out){auto&c=*static_cast<Context*>(p);if(!event(c,3,callback,arg,e.word(0x840))||(c.h[6]&256))return false;++c.statements;e.word(0x34,e.word(0x34)+(arg&1));out=arg+c.statements*0x9e3779b9u;return true;}
bool acquire(void*p,Word&word){auto&c=*static_cast<Context*>(p);if(!event(c,4,0xc860))return false;word=0x12345678;return true;}
bool free_buffer(void*p,Word handle){return event(*static_cast<Context*>(p),5,handle);}
bool release(void*p,Word word){return event(*static_cast<Context*>(p),6,word);}
int main(){
 _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
 for(;;){Context c;if(std::fread(c.h,sizeof c.h,1,stdin)!=1)return std::ferror(stdin)?2:0;if(c.h[4]>65536)return 3;
  std::array<std::uint8_t,0x870> bytes;if(std::fread(bytes.data(),bytes.size(),1,stdin)!=1)return 4;c.file.resize(c.h[4]);if(c.h[4]&&std::fread(c.file.data(),c.h[4],1,stdin)!=1)return 5;
  Environment env{bytes.data(),bytes.size(),0x510000};Workspace w;w.saved_lock=0xabcddcba;c.env=&env;c.workspace=&w;
  Services s{&c,resolve,read,diagnostic,classification,statement,acquire,free_buffer,release};if(c.h[6]&512)s.diagnostic=nullptr;
  Result r;if(c.h[0]==1){Read out;r=select_read(env,c.h[7],c.h[1]!=0,s,out);}else r=load(env,(c.h[6]&4)?0:0x530000,c.h[1],c.h[2],s,w);
  const Word first=Word(r.boundary);if(c.h[6]&1){c.h[5]=0;r=cleanup(s,w);}if(c.h[6]&2)r=load(env,0x530000,c.h[1],c.h[2],s,w);
  Word header[]={Word(r.boundary),r.value,c.classes,c.digest,Word(c.events.size()),w.saved_lock,c.statements,first,Word(w.owns_buffer),Word(w.finished),w.cleanup_stage,Word(w.parser_boundary),w.sum,w.read_offset,w.line_end};
  if(std::fwrite(header,sizeof header,1,stdout)!=1||std::fwrite(bytes.data(),bytes.size(),1,stdout)!=1)return 6;
  for(const auto&e:c.events)if(std::fwrite(e.data(),16,1,stdout)!=1)return 7;
 }
}
