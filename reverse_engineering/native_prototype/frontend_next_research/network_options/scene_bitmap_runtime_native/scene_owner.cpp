#include "scene_owner.hpp"
#include <cstring>
namespace eqoa::ntgui_scene_bitmap {namespace {
struct Owner {
 Runtime&runtime;const SceneResources&resources;SceneState&state;
 bool fail(SceneFault fault,Word entry){if(state.fault==SceneFault::Ok){state.fault=fault;state.failed_entry=entry;}return false;}
 const std::uint8_t*field(Word id,std::size_t n,std::size_t*available=nullptr){
  for(std::size_t i=0;i<resources.count;++i){const auto&r=resources.spans[i];if(id>=r.id&&id-r.id<=r.bytes&&n<=r.bytes-(id-r.id)){if(available)*available=r.bytes-(id-r.id);return r.data+(id-r.id);}}
  fail(SceneFault::MissingResource,0x11b760);return nullptr;
 }
 bool string(Word id,ntgui_bitmap_factory::Name&name){std::size_t n=0;const auto*p=field(id,1,&n);if(!p)return false;
  if(n>65536)n=65536;std::size_t length=0;while(length<n&&p[length])++length;if(length==n)return fail(SceneFault::MissingResource,0x14b32c);name={p,length+1};return true;
 }
 bool invoke(const ntgui_scene::Event&e,Word&result){
  using Op=ntgui_scene::Operation;
  if(e.operation==Op::Dictionary){const std::uint64_t address=std::uint64_t(resources.dictionary)+std::uint64_t(e.a)*4;if(address>0xffffffffu)return fail(SceneFault::MissingResource,0x11b760);const auto*p=field(Word(address),4);if(!p)return false;std::memcpy(&result,p,4);return true;}
  if(e.operation==Op::Create){Word klass=e.a==0x1513b4?0x1c2d08:e.a==0x161d24?0x1c6400:e.a==0x166958?0x1c7478:0;if(!klass||e.property_count>32)return fail(SceneFault::InvalidInput,e.a);
   ntgui_bitmap_factory::Name name;if(!string(e.c,name))return false;
   for(Word i=0;i<e.property_count;++i){const auto&p=e.properties[i];state.properties[i]={p.key,p.value,p.is_color?p.color.bytes:nullptr,p.is_color?16u:0u};}
   const ntgui_bitmap_factory::Request request{klass,e.b,name,state.properties,e.property_count};if(runtime.construct(request,result)!=Fault::Ok)return fail(SceneFault::RuntimeFailure,runtime.failure().entry);return true;
  }
  if(e.operation==Op::Tail||e.operation==Op::Hide){const Word method=e.operation==Op::Tail?0x14b1a8:0x14cfb8;if(runtime.execute(method,e.id,nullptr,0)!=Fault::Ok)return fail(SceneFault::RuntimeFailure,runtime.failure().entry);return true;}
  if(e.operation==Op::Properties){
   if(e.property_count>32)return fail(SceneFault::InvalidInput,0x14c93c);
   for(Word i=0;i<e.property_count;++i){const auto&p=e.properties[i];state.properties[i]={p.key,p.value,p.is_color?p.color.bytes:nullptr,p.is_color?16u:0u};}
   std::uint64_t value=0;if(runtime.properties(e.id,state.properties,e.property_count,value)!=Fault::Ok)return fail(SceneFault::RuntimeFailure,runtime.failure().entry);result=Word(value);return true;
  }
  if(e.operation==Op::RegisterEvent){if(runtime.register_event(e.id,e.a,e.b,e.c,result)!=Fault::Ok)return fail(SceneFault::RuntimeFailure,runtime.failure().entry);return true;}
  if(e.operation==Op::Help){if(runtime.bind_help(e.id,e.a)!=Fault::Ok)return fail(SceneFault::RuntimeFailure,runtime.failure().entry);return true;}
  if(e.operation==Op::HideCommonHelpers&&runtime.common_bound()){if(runtime.hide_common_helpers()!=Fault::Ok)return fail(SceneFault::RuntimeFailure,runtime.failure().entry);return true;}
  Word entry=e.operation==Op::Properties?0x14c93c:e.operation==Op::RegisterEvent?0x14ca54:e.operation==Op::Help?0x10db58:0x137358;return fail(SceneFault::UnsupportedService,entry);
 }
 static bool call(void*u,const ntgui_scene::Event&e,Word&result){auto&o=*static_cast<Owner*>(u);auto&s=o.state;if(s.fault!=SceneFault::Ok)return false;if(s.calls>=128)return o.fail(SceneFault::TraceExhausted,0x136458);
  if(s.property_count>1536||e.property_count>1536-s.property_count)return o.fail(SceneFault::TraceExhausted,0x136458);
  auto&trace=s.events[s.calls++];trace={Word(e.operation),e.id,e.a,e.b,e.c,0,0,s.property_count,e.property_count};
  for(Word i=0;i<e.property_count;++i)s.property_trace[s.property_count++]=e.properties[i];
  bool okay=o.invoke(e,result);trace.result=result;trace.completed=okay;return okay;
 }
};
bool overlaps(const void*a,std::size_t an,const void*b,std::size_t bn){auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return an&&bn&&(x<=y?y-x<an:x-y<bn);}
}
SceneFault construct_scene(Runtime&r,const ntgui_scene::Input&input,const SceneResources&resources,SceneState&state) noexcept {
 const auto*storage=r.storage();if(!storage||!resources.spans||!resources.count||resources.count>16||!resources.dictionary)return SceneFault::InvalidInput;
 const void*controls[]={&r,&input,&resources,&state,resources.spans,storage,storage->arena};const std::size_t sizes[]={sizeof r,sizeof input,sizeof resources,sizeof state,resources.count*sizeof(Resource),sizeof(*storage),storage->arena_bytes};
 for(unsigned i=0;i<7;++i)for(unsigned j=0;j<i;++j)if(overlaps(controls[i],sizes[i],controls[j],sizes[j]))return SceneFault::InvalidInput;
 for(std::size_t i=0;i<resources.count;++i){const auto&a=resources.spans[i];if(!a.id||!a.data||!a.bytes||a.bytes>0x1000000||std::uint64_t(a.id)+a.bytes>0x100000000ull||reinterpret_cast<std::uintptr_t>(a.data)>UINTPTR_MAX-a.bytes)return SceneFault::InvalidInput;
  for(unsigned j=0;j<7;++j)if(overlaps(a.data,a.bytes,controls[j],sizes[j]))return SceneFault::InvalidInput;
  for(std::size_t j=0;j<i;++j){const auto&b=resources.spans[j];if(std::uint64_t(a.id)<std::uint64_t(b.id)+b.bytes&&std::uint64_t(b.id)<std::uint64_t(a.id)+a.bytes)return SceneFault::InvalidInput;}
 }
 const auto root=r.find(input.root);if(root.bytes!=0x19c0)return SceneFault::InvalidInput;
 if(state.fault!=SceneFault::Ok)return state.fault;Owner owner{r,resources,state};const ntgui_scene::Services services{&owner,Owner::call};
 const auto status=ntgui_scene::construct(input,services,state.construction);
 if(status!=ntgui_scene::Status::Ok&&state.fault==SceneFault::Ok){state.fault=SceneFault::InvalidInput;state.failed_entry=0x136458;}return state.fault;
}
}
