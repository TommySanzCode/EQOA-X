#include "../label_lifecycle_native/label.hpp"
#include "../label_lifecycle_native/font_measure.hpp"
#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <new>
#include <vector>

namespace l=eqoa::ntgui_label;
namespace cb=eqoa::ntgui_callbacks;
using l::Word;using l::Id;using l::Status;
static unsigned cases=0,checks=0,failures=0;
static const char* current="";
static void start(const char* name){current=name;++cases;}
static void check(bool okay,const char* reason){++checks;if(!okay){++failures;std::fprintf(stderr,"FAIL %s: %s\n",current,reason);}}
static Word bits(float f){Word w;std::memcpy(&w,&f,4);return w;}
static Word word(const void* p){Word w;std::memcpy(&w,p,4);return w;}

// Real host-owned regions and a trace of resource operations. Failed releases
// retain their live flag; successful allocation remains owned even if its
// service deliberately returns false. There is no automatic success cleanup.
struct Fixture {
 alignas(16) unsigned char image[2592]{};
 unsigned char sources[3][32]{};
 alignas(16) unsigned char blocks[4][128]{};
 bool live[4]{};
 l::State state{};l::Services services{};
 cb::Node nodes[2]{};cb::Frame frames[8]{};cb::State callback_state{};
 cb::Storage callback_storage{};cb::Services callback_services{};
 unsigned events[64]{},event_count=0,allocations=0;
 int resolve_mode=0,alloc_mode=0,fail_stage=0,reenter_stage=0;
 bool mutate_source=false,mutate_second=false,mutate_release=false;
 Word left=bits(1.0f),right=bits(13.75f);
 l::Object object(){return {0x2500000,image,2528};}
 Word get(unsigned at)const{return word(image+at);}
 void put(unsigned at,Word v){std::memcpy(image+at,&v,4);}
 void event(unsigned n){if(event_count<64)events[event_count++]=n;}
 bool enter(int stage){if(reenter_stage==stage)check(l::run(state,services,0x154428,object())==Status::Reentrant,"nested call must reject");return fail_stage!=stage;}
 void reset(){
  *this=Fixture{};std::memset(image,0xa5,sizeof(image));std::memset(blocks,0xcc,sizeof(blocks));
  std::memcpy(sources[0],"alpha",6);std::memcpy(sources[1],"bravo",6);std::memcpy(sources[2],"gamma",6);
  put(0x924,0);put(0x928,0);put(0x980,0);put(0x984,0);put(0x988,0);put(0x9b8,bits(1));put(0x9ac,0);
  services={this,resolve,allocate,release,token,info,measure,&callback_storage,&callback_services};
  nodes[0].id=100;nodes[0].words[0]=200;nodes[1].id=200;
  callback_state.remaining=64;callback_storage={nodes,2,frames,8,&callback_state};
  callback_services.user=this;callback_services.release=callback_release;
 }
 static bool resolve(void* u,Id id,l::String& out){
  auto& f=*static_cast<Fixture*>(u);f.event(1000+id);
  if(!f.enter(1))return false;
  out={id,f.sources[id>=1&&id<=3?id-1:0],32};
  if(f.resolve_mode==1)out.id=id+1;
  if(f.resolve_mode==2)out.data=nullptr;
  if(f.resolve_mode==3)out.bytes=0;
  if(f.resolve_mode==4)out={id,reinterpret_cast<unsigned char*>(&f.state),sizeof(f.state)};
  if(f.resolve_mode==5)out={id,reinterpret_cast<unsigned char*>(&f.services),sizeof(f.services)};
  if(f.resolve_mode==6)out={id,f.image+0x58,32};
  if(f.resolve_mode==7)out={id,reinterpret_cast<unsigned char*>(UINTPTR_MAX-15),32};
  return true;
 }
 static bool allocate(void* u,Word bytes,l::String& out){
  auto& f=*static_cast<Fixture*>(u);f.event(2000+bytes);unsigned index=f.allocations++;
  out={0x1000+index*0x100,f.blocks[index%4],128};f.live[index%4]=true;
  if(f.mutate_source)std::memcpy(f.sources[0],"UVWXYZ",6);
  if(f.alloc_mode==1)out={};
  if(f.alloc_mode==2)out={0,f.blocks[0],128};
  if(f.alloc_mode==3)out.bytes=bytes-1;
  if(f.alloc_mode==4)out={1,f.sources[0],32};
  if(f.alloc_mode==5)out={0x1000,f.image,2528};
  if(f.alloc_mode==6)out={0x1000,reinterpret_cast<unsigned char*>(&f.services),sizeof(f.services)};
  if(f.alloc_mode==7&&index)out={0x1000,f.blocks[0],128};
  if(f.alloc_mode==8&&index)out={0x1000,f.blocks[1],128};
  if(f.alloc_mode==9&&index)out={0x1100,f.blocks[0]+32,64};
  if(f.alloc_mode==10)out={0x1000,reinterpret_cast<unsigned char*>(f.nodes),sizeof(f.nodes)};
  if(f.alloc_mode==11)out={0x1000,reinterpret_cast<unsigned char*>(UINTPTR_MAX-15),128};
  return f.enter(2);
 }
 static bool token(void* u,Word& out){auto& f=*static_cast<Fixture*>(u);f.event(3000);out=0x1234;return f.enter(3);}
 static bool info(void* u,l::Span out){auto& f=*static_cast<Fixture*>(u);f.event(4000);out.data[0]=0x56;if(f.mutate_second)f.put(0x988,3);return f.enter(4);}
 static bool measure(void* u,Id id,Word scale,Word spacing,Word (&out)[4]){
  auto& f=*static_cast<Fixture*>(u);f.event(5000+id);check(scale==f.get(0x9b8)&&spacing==f.get(0x9ac),"live measure arguments");
  out[0]=bits(-8);out[1]=bits(99);out[2]=f.left;out[3]=f.right;return f.enter(5);
 }
 static bool release(void* u,Id id){auto& f=*static_cast<Fixture*>(u);f.event(6000+id);if(f.mutate_release)f.put(0x928,3);bool okay=f.enter(6);if(okay&&id>=0x1000&&id<=0x1300)f.live[(id-0x1000)/0x100]=false;return okay;}
 static bool callback_release(void* u,Id id){auto& f=*static_cast<Fixture*>(u);f.event(7000+id);return f.enter(7);}
 Status run(Word entry){return l::run(state,services,entry,object());}
 bool tail_ok()const{for(unsigned i=2528;i<sizeof(image);++i)if(image[i]!=0xa5)return false;return true;}
};
static Fixture f;

static void label_cases(){
 start("pre clears only three original words");f.reset();auto before=std::array<unsigned char,2592>{};std::memcpy(before.data(),f.image,sizeof(f.image));
 check(f.run(0x154428)==Status::Ok,"pre success");for(unsigned i=0;i<sizeof(f.image);++i){bool zero=(i>=0x924&&i<0x92c)||(i>=0x980&&i<0x984);check(f.image[i]==(zero?0:before[i]),"exact pre image");}check(!f.state.busy,"guard released");
 for(int variant=0;variant<8;++variant){start("invalid object preflight");f.reset();auto o=f.object();
  if(variant==0)o.id=0;if(variant==1)o.data=nullptr;if(variant==2)o.bytes=2527;if(variant==3)o.bytes=65537;
  if(variant==4)o.data=reinterpret_cast<unsigned char*>(&f.state);if(variant==5)o.data=reinterpret_cast<unsigned char*>(&f.services);
  if(variant==7)o.data=reinterpret_cast<unsigned char*>(UINTPTR_MAX-15);
  Word entry=variant==6?0xdeadbeef:0x154428;auto expected=variant==6?Status::UnknownEntry:Status::InvalidOwnedInput;
  check(l::run(f.state,f.services,entry,o)==expected,"exact preflight status");check(f.event_count==0,"no service");check(f.get(0x934)==0xa5a5a5a5,"untouched image");check(f.run(0x154428)==expected,"sticky failure");check(!f.state.busy,"guard remains clear");}
 start("absent optional hooks and zero strings");f.reset();f.services.resolve=nullptr;f.services.allocate=nullptr;f.services.context_token=nullptr;f.services.context_info=nullptr;f.services.measure=nullptr;
 check(f.run(0x154464)==Status::Ok,"zero input success");check(f.get(0x924)==0&&f.get(0x928)==0&&f.get(0x930)==0&&f.get(0x934)==0,"zero result");check(f.image[0x938]==0xa5&&f.event_count==0,"absent info preserves bytes");
 for(int missing=0;missing<2;++missing){start("required duplicate services");f.reset();f.put(0x984,1);if(missing)f.services.allocate=nullptr;else f.services.resolve=nullptr;check(f.run(0x154464)==Status::MissingService,"missing duplicate service");check(f.get(0x984)==1&&f.get(0x924)==0&&f.event_count==0,"pre-copy prefix");}
 for(int mode=0;mode<6;++mode){start("resolver boundary");f.reset();f.put(0x984,1);f.resolve_mode=mode;if(!mode)f.fail_stage=1;check(f.run(0x154464)==(mode?Status::InvalidOwnedInput:Status::ServiceFailure),"resolver failure");check(f.allocations==0&&f.get(0x984)==1&&f.get(0x924)==0,"no copy after rejected resolver");}
 start("unterminated source");f.reset();f.put(0x984,1);std::memset(f.sources[0],'Q',32);check(f.run(0x154464)==Status::UnterminatedString,"bounded strlen");check(f.allocations==0,"no allocation");
 start("source span cannot wrap uintptr");f.reset();f.put(0x984,1);f.resolve_mode=7;check(f.run(0x154464)==Status::InvalidOwnedInput,"wrapped source rejected");check(f.allocations==0&&f.get(0x984)==1,"no dereference or copy");
 start("legitimate name inside label image");f.reset();f.put(0x984,1);f.resolve_mode=6;std::memcpy(f.image+0x58,"inside",7);check(f.run(0x154464)==Status::Ok,"inline source allowed");check(std::memcmp(f.blocks[0],"inside",7)==0,"inline name copied");
 start("ordinary allocation failure");f.reset();f.put(0x984,1);f.put(0x988,2);f.alloc_mode=1;check(f.run(0x154464)==Status::Ok,"original null allocation normal");check(f.allocations==2&&f.get(0x924)==0&&f.get(0x928)==0&&f.get(0x984)==0&&f.get(0x988)==0&&f.get(0x930)==0,"later source phases still execute");
 for(int mode: {2,3,4,5,6,10,11}){start("invalid allocation pre-copy");f.reset();f.put(0x984,1);f.alloc_mode=mode;check(f.run(0x154464)==Status::InvalidAllocation,"allocation rejected");check(f.get(0x924)==0&&f.get(0x984)==1&&f.blocks[0][0]==0xcc,"no copy or pointer publication");check(f.tail_ok(),"image canary");}
 for(int mode: {7,8,9}){start("second allocation freshness");f.reset();f.put(0x984,1);f.put(0x988,2);f.alloc_mode=mode;check(f.run(0x154464)==Status::InvalidAllocation,"reused id or full owned span rejected");check(f.get(0x924)==0x1000&&f.get(0x984)==0&&f.get(0x928)==0&&f.get(0x988)==2,"earlier copy retained, second unpublished");check(std::memcmp(f.blocks[0],"alpha",6)==0&&f.blocks[0][32]==0xcc,"first full region remains intact");check(f.get(0x934)==0x1234&&f.image[0x938]==0x56,"context prefix retained");}
 start("failed allocator retains its resource");f.reset();f.put(0x984,1);f.fail_stage=2;check(f.run(0x154464)==Status::ServiceFailure,"allocator false");check(f.live[0]&&f.blocks[0][0]==0xcc&&f.get(0x924)==0&&f.get(0x984)==1,"physical allocation retained without copy or fake free");
 start("saved strlen reads live source after allocation");f.reset();f.put(0x984,1);f.mutate_source=true;check(f.run(0x154464)==Status::Ok,"mutating allocator success");check(std::memcmp(f.blocks[0],"UVWXYZ",6)==0&&f.blocks[0][6]==0xcc,"saved six bytes copied even if terminator changed");
 for(int stage: {3,4}){start("backend failure mutation prefix");f.reset();f.put(0x984,1);f.put(0x988,2);f.fail_stage=stage;check(f.run(0x154464)==Status::ServiceFailure,"context failure");check(f.get(0x924)==0x1000&&f.get(0x984)==0&&f.get(0x988)==2&&f.allocations==1,"first copy retained");check(f.get(0x934)==(stage==3?0xa5a5a5a5:0x1234),"token only stored after acceptance");check(f.image[0x938]==(stage==4?0x56:0xa5),"partial info write retained");}
 start("context rereads live second source");f.reset();f.put(0x988,2);f.mutate_second=true;check(f.run(0x154464)==Status::Ok,"middle success");check(std::memcmp(f.blocks[0],"gamma",6)==0&&f.get(0x930)==12,"mutated text measured");
 start("missing measure");f.reset();f.put(0x928,2);f.services.measure=nullptr;check(f.run(0x1544e0)==Status::MissingService&&f.get(0x930)==0xa5a5a5a5,"unpublished width");
 const float extents[]={12.75f,-12.75f,-2147483648.0f,2147483648.0f,INFINITY,NAN};
 for(unsigned i=0;i<6;++i){start("measurement conversion boundary");f.reset();f.put(0x928,2);f.left=0;f.right=bits(extents[i]);check(f.run(0x1544e0)==(i<3?Status::Ok:Status::MeasurementBoundary),"extent conversion status");Word expected=i==0?12:i==1?Word(-12):i==2?0x80000000u:0xa5a5a5a5u;check(f.get(0x930)==expected,"source truncation or no result");}
 start("missing destructor resources");f.reset();f.put(0x924,1);f.services.release=nullptr;check(f.run(0x15453c)==Status::MissingService&&f.get(0x924)==1,"no fabricated release");
 start("failed release retains physical resource");f.reset();f.put(0x924,0x1000);f.put(0x928,0x1100);f.live[0]=f.live[1]=true;f.fail_stage=6;check(f.run(0x15453c)==Status::ServiceFailure,"release false");check(f.live[0]&&f.live[1]&&f.event_count==1,"failed first release cannot free either resource");check(f.get(0x924)==0x1000&&f.get(0x928)==0x1100,"source IDs remain");
 start("callback destruction followed by live strings");f.reset();f.put(0x980,100);f.put(0x924,1);f.put(0x928,2);check(f.run(0x15453c)==Status::Ok,"destructor success");check(f.event_count==4&&f.events[0]==7200&&f.events[1]==7100&&f.events[2]==6001&&f.events[3]==6002,"tail-first list then strings");check(f.get(0x980)==0&&f.get(0x924)==1&&f.get(0x928)==2,"only callback head is cleared");
 start("release reloads next owned id");f.reset();f.put(0x924,1);f.put(0x928,2);f.mutate_release=true;check(f.run(0x15453c)==Status::Ok,"release success");check(f.event_count==2&&f.events[0]==6001&&f.events[1]==6003,"second pointer is live after first release");
 for(int variant=0;variant<4;++variant){start("callback disposal failure prefix");f.reset();f.put(0x980,100);f.put(0x924,1);f.put(0x928,2);if(variant==0)f.services.callbacks=nullptr;if(variant==1)f.services.callback_services=nullptr;if(variant==2)f.fail_stage=7;if(variant==3)f.nodes[1].words[0]=999;
  check(f.run(0x15453c)==(variant<2?Status::MissingService:Status::CallbackFailure),"callback failure mapped");check(f.get(0x980)==100&&f.get(0x924)==1&&f.get(0x928)==2,"failed list not cleared or strings freed");check(f.event_count==(variant==2?1u:0u),"exact failure prefix");}
 for(int which=0;which<6;++which){start("callback control cannot alias label owner");f.reset();f.put(0x980,100);
  if(which==0)f.services.callbacks=new(f.image+0x100) cb::Storage(f.callback_storage);
  if(which==1)f.services.callback_services=new(f.image+0x100) cb::Services(f.callback_services);
  if(which==2)f.callback_storage.state=new(f.image+0x100) cb::State(f.callback_state);
  if(which==3){auto* n=new(f.image+0x100) cb::Node(f.nodes[0]);new(f.image+0x100+sizeof(cb::Node)) cb::Node(f.nodes[1]);f.callback_storage.nodes=n;}
  if(which==4){f.callback_storage.frames=reinterpret_cast<cb::Frame*>(f.image+0x100);}
  if(which==5){f.callback_storage.nodes=reinterpret_cast<cb::Node*>(&f.services);}
  check(f.run(0x15453c)==Status::InvalidOwnedInput,"overlap rejected before callback owner starts");check(f.event_count==0&&f.get(0x980)==100,"no release or head clear");}
 for(int which=0;which<5;++which){start("callback owner spans cannot wrap uintptr");f.reset();f.put(0x980,100);void* near_end=reinterpret_cast<void*>(UINTPTR_MAX-1);
  if(which==0)f.services.callbacks=static_cast<cb::Storage*>(near_end);if(which==1)f.services.callback_services=static_cast<cb::Services*>(near_end);
  if(which==2)f.callback_storage.state=static_cast<cb::State*>(near_end);if(which==3)f.callback_storage.nodes=static_cast<cb::Node*>(near_end);if(which==4)f.callback_storage.frames=static_cast<cb::Frame*>(near_end);
  check(f.run(0x15453c)==Status::InvalidOwnedInput,"wrapped callback span rejected");check(f.get(0x980)==100&&f.event_count==0,"no callback dereference or cleanup");}
 for(int stage=1;stage<=7;++stage){start("same label owner reentry");f.reset();f.reenter_stage=stage;Word entry=0x154464;
  if(stage<=4)f.put(0x984,1);if(stage==5){entry=0x1544e0;f.put(0x928,2);}if(stage==6){entry=0x15453c;f.put(0x924,1);f.put(0x928,2);}if(stage==7){entry=0x15453c;f.put(0x980,100);f.put(0x924,1);}
  check(f.run(entry)==Status::Reentrant,"sticky reentry overrides true outer hook");check(!f.state.busy,"guard unwound");unsigned n=f.event_count;check(f.run(0x154428)==Status::Reentrant&&f.event_count==n,"later calls cannot mutate");
  if(stage<=2)check(f.get(0x924)==0&&f.get(0x984)==1,"no first pointer publication");if(stage==3||stage==4)check(f.get(0x924)==0x1000,"earlier copy retained");if(stage==5)check(f.get(0x930)==0xa5a5a5a5,"width not committed");if(stage==6)check(f.event_count==1,"no second release");if(stage==7)check(f.get(0x980)==100&&f.get(0x924)==1,"label head/string stores not committed");}
}

struct FontFixture {
 l::FontMeasurement context{};eqoa::ntgui_text_draw::State cache{};
 unsigned char text[64]{};Word output[4]{};unsigned calls=0;int mode=0;
 static bool resolve(void* u,Id id,l::String& out){auto& f=*static_cast<FontFixture*>(u);++f.calls;
  if(f.mode==1)return false;out={id,f.text,sizeof(f.text)};
  if(f.mode==2)out.id=id+1;if(f.mode==3)out.data=nullptr;if(f.mode==4)out.bytes=0;
  if(f.mode==5)out={id,reinterpret_cast<unsigned char*>(&f.context),sizeof(f.context)};
  if(f.mode==6){Word nested[4]={11,22,33,44};check(l::measure_font(f.context,2,bits(2),32,nested)==Status::Reentrant,"same-context nested resolver blocked");check(nested[0]==11&&nested[3]==44,"nested output untouched");return false;}
  if(f.mode==7)out={id,reinterpret_cast<unsigned char*>(&f.cache),sizeof(f.cache)};
  if(f.mode==8)out={id,reinterpret_cast<unsigned char*>(f.output),sizeof(f.output)};
  if(f.mode==9)out={id,reinterpret_cast<unsigned char*>(UINTPTR_MAX-15),32};
  return true;
 }
 void reset(const std::vector<unsigned char>& font){*this=FontFixture{};std::memcpy(text,"Network Setup",14);for(Word& w:output)w=0x12345678;context.font={font.data(),font.size()};context.state=&cache;context.user=this;context.resolve=resolve;}
};
static FontFixture ff;
static void font_cases(const std::vector<unsigned char>& font){
 start("actual PF measurement");ff.reset(font);check(l::measure_font(ff.context,1,bits(1),0,ff.output)==Status::Ok,"actual glyph measurement succeeds");check(ff.output[0]==0&&ff.output[2]==0&&ff.output[1]!=0&&ff.output[3]!=0,"original bounds ordering");check(!ff.context.busy&&ff.calls==1,"resolver and guard");
 for(int which=0;which<3;++which){start("original cold font cache sentinels");ff.reset(font);if(which!=1)ff.cache.cached_scale=-1;if(which!=0)ff.cache.cached_spacing=0x7fffffff;
  check(l::measure_font(ff.context,1,bits(1),Word(-17),ff.output)==Status::Ok,"cold cache accepts actual PF");check(ff.cache.cached_scale==1&&ff.cache.effective_scale==1&&ff.cache.cached_spacing==-17&&ff.cache.pixel_spacing==-1,"source initial setters truncate spacing toward zero");check(ff.output[1]!=0&&ff.output[3]!=0&&!ff.context.busy,"cold measurement publishes only completed result");}
 for(int missing=0;missing<3;++missing){start("missing PF adapter service");ff.reset(font);if(missing==0)ff.context.state=nullptr;if(missing==1)ff.context.resolve=nullptr;check(l::measure_font(ff.context,missing==2?0:1,bits(1),0,ff.output)==Status::MissingService,"missing PF input");check(ff.output[0]==0x12345678&&ff.calls==0,"no output/service");}
 for(int mode=1;mode<=9;++mode){start("font resolver ownership boundary");ff.reset(font);ff.mode=mode;auto before=ff.cache;auto expected=mode==1?Status::ServiceFailure:mode==6?Status::Reentrant:Status::InvalidOwnedInput;
  check(l::measure_font(ff.context,1,bits(1),0,ff.output)==expected,"font resolver status");check(std::memcmp(&before,&ff.cache,sizeof(before))==0,"shared cache unchanged on failure");check(ff.output[0]==0x12345678&&ff.output[3]==0x12345678,"outer output unchanged");check(!ff.context.busy,"font guard released");unsigned calls=ff.calls;check(l::measure_font(ff.context,1,bits(1),0,ff.output)==expected&&ff.calls==calls,"font failure sticky");}
 start("unterminated font text");ff.reset(font);std::memset(ff.text,'Q',sizeof(ff.text));auto before=ff.cache;check(l::measure_font(ff.context,1,bits(1),0,ff.output)==Status::MeasurementBoundary,"NUL ownership boundary");check(std::memcmp(&before,&ff.cache,sizeof(before))==0&&ff.output[0]==0x12345678,"no cache/output commit");
 for(Word scale: {0x7fc00000u,0x7f800000u}){start("invalid font scale");ff.reset(font);auto old=ff.cache;check(l::measure_font(ff.context,1,scale,0,ff.output)==Status::MeasurementBoundary,"invalid scale boundary");check(std::memcmp(&old,&ff.cache,sizeof(old))==0&&ff.output[3]==0x12345678,"no partial cache/output");}
 for(int variant=0;variant<4;++variant){start("font output descriptor aliases");ff.reset(font);Word* out=ff.output;
  if(variant==0)out=reinterpret_cast<Word*>(&ff.context);if(variant==1)out=reinterpret_cast<Word*>(&ff.cache);if(variant==2)ff.context.state=reinterpret_cast<eqoa::ntgui_text_draw::State*>(&ff.context);if(variant==3)ff.context.font={reinterpret_cast<const unsigned char*>(&ff.context),sizeof(ff.context)};
  check(l::measure_font(ff.context,1,bits(1),0,*reinterpret_cast<Word(*)[4]>(out))==Status::InvalidOwnedInput,"alias preflight");check(ff.calls==0,"alias rejected before resolver");}
 for(int variant=0;variant<2;++variant){start("font/cache spans cannot wrap uintptr");ff.reset(font);
  if(variant==0)ff.context.font={reinterpret_cast<const unsigned char*>(UINTPTR_MAX-15),32};else ff.context.state=reinterpret_cast<eqoa::ntgui_text_draw::State*>(UINTPTR_MAX-15);
  check(l::measure_font(ff.context,1,bits(1),0,ff.output)==Status::InvalidOwnedInput,"wrapped font/cache preflight");check(ff.calls==0&&ff.output[0]==0x12345678,"no resolver or result");}
}
int main(int argc,char** argv){if(argc!=2)return 2;std::ifstream input(argv[1],std::ios::binary);std::vector<unsigned char> font{std::istreambuf_iterator<char>(input),{}};if(font.empty())return 3;label_cases();font_cases(font);std::printf("{\"cases\":%u,\"checks\":%u,\"failures\":%u}\n",cases,checks,failures);return failures?1:0;}
