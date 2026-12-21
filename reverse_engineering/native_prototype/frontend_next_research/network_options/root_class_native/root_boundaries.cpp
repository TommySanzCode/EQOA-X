#include "root.hpp"
#include <cstdio>
#include <cstring>
#include <cstdlib>
using namespace eqoa::ntgui_root;
constexpr unsigned IMAGE=0x6900;constexpr Id OBJ=0x2100000;
struct Fixture {Word entry,object,mode,index_id;unsigned char index[208],bytes[IMAGE];};
static Fixture seed;static unsigned checks=0;
static void check(bool value){++checks;if(!value){std::fprintf(stderr,"failed assertion %u\n",checks);std::exit(1);}}
struct Owner {
 unsigned char bytes[IMAGE];eqoa::ntgui_packets::Index index;State state;Region regions[3];World world;Services services;unsigned mode=0,calls=0;Id heads[2]{};
 Owner():world{regions,3},services{this,release}{std::memcpy(bytes,seed.bytes,IMAGE);index.id=seed.index_id;std::memcpy(index.bytes,seed.index,208);regions[0]={OBJ,bytes,0x6000};regions[1]={0x1c2800,bytes+0x6000,0x800};regions[2]={0x502e00,bytes+0x6800,0x100};}
 Word get(unsigned off){Word v=0;std::memcpy(&v,bytes+off,4);return v;}
 void put(unsigned off,Word v){std::memcpy(bytes+off,&v,4);}
 Status call(Word entry,Id obj=OBJ){return run(state,world,services,index,entry,obj);}
 static bool release(void*u,Id head){auto&o=*static_cast<Owner*>(u);check(o.calls<2);o.heads[o.calls++]=head;
  if(o.mode==1)return false;
  if(o.mode==2){check(o.call(0x14f314)==Status::Reentrant);return true;}
  if(o.mode==3)o.put(0x9b0,0x7654321);
  return true;
 }
};
static Owner* fresh(){return new Owner;}
int main(int argc,char**argv){
 if(argc!=2)return 2;auto*f=std::fopen(argv[1],"rb");if(!f)return 3;check(std::fread(&seed,1,sizeof seed,f)==sizeof seed);std::fclose(f);
 {auto*o=fresh();unsigned char before[56];std::memcpy(before,o->bytes+0x9ac,56);check(o->call(0x14f314)==Status::Ok);for(unsigned n=0;n<14;++n)check(o->get(0x9ac+n*4)==0);delete o;}
 {auto*o=fresh();o->index.id=0;auto old_packet=o->get(0x8e0),old_tail=o->get(0x990);o->put(0x9a8,9);check(o->call(0x14f33c)==Status::InvalidIndex);check(o->state.failed_at==0x14f934);check(o->get(0x9a8)==0);check(o->get(0x9c8)==0);check(o->get(0x19b4)==0);check(o->get(0x8e0)==old_packet);check(o->get(0x990)==old_tail);check(o->call(0x14f314)==Status::InvalidIndex);check(o->get(0x990)==old_tail);delete o;}
 {auto*o=fresh();o->index.bytes[0x45*2]^=1;auto old=o->get(0x8e0);check(o->call(0x14f934)==Status::InvalidIndex);check(o->get(0x8e0)==old);delete o;}
 for(unsigned mode=0;mode<4;++mode){auto*o=fresh();o->put(0x9ac,0x1234567);o->put(0x9b0,0x2345678);o->mode=mode;
  auto expected=mode==1?Status::ServiceFailure:mode==2?Status::Reentrant:Status::Ok;check(o->call(0x14f3b4)==expected);
  check(o->calls==(mode==1||mode==2?1u:2u));check(o->heads[0]==0x1234567);
  if(expected==Status::Ok){check(o->get(0x9ac)==0);check(o->get(0x9b0)==0);check(o->heads[1]==(mode==3?0x7654321u:0x2345678u));}
  else{check(o->get(0x9ac)==0x1234567);check(o->get(0x9b0)==0x2345678);check(!o->state.busy);}delete o;
 }
 {auto*o=fresh();o->put(0x9ac,0x1234567);o->services.release_list=nullptr;check(o->call(0x14f3b4)==Status::MissingService);check(o->state.failed_at==0x151464);check(o->get(0x9ac)==0x1234567);delete o;}
 {auto*o=fresh();o->regions[0].bytes=0x19bf;auto old=o->get(0x9ac);check(o->call(0x14f314)==Status::UnmappedField);check(o->get(0x9ac)==old);delete o;}
 {auto*o=fresh();o->regions[1].address=OBJ;auto old=o->get(0x9ac);check(o->call(0x14f314)==Status::InvalidOwnership);check(o->state.status==Status::Ok);check(o->get(0x9ac)==old);delete o;}
 {auto*o=fresh();o->regions[1].data=o->bytes;check(o->call(0x14f314)==Status::InvalidOwnership);delete o;}
 {auto*o=fresh();auto*alias=reinterpret_cast<State*>(o->bytes);unsigned char old[sizeof(State)];std::memcpy(old,alias,sizeof old);check(run(*alias,o->world,o->services,o->index,0x14f314,OBJ)==Status::InvalidOwnership);check(!std::memcmp(old,alias,sizeof old));delete o;}
 {auto*o=fresh();check(o->call(0xdeadbeef)==Status::UnsupportedEntry);check(o->state.failed_at==0xdeadbeef);delete o;}
 {auto*o=fresh();o->put(0x54,0x1234567);auto old=o->get(0x8e0);check(o->call(0x14f33c)==Status::GeometryFailure);check(o->state.failed_at==0x14b164);check(o->get(0x8e0)==old);check(o->get(0x9c8)==0);delete o;}
 std::printf("%u root boundary assertions passed\n",checks);return 0;
}
