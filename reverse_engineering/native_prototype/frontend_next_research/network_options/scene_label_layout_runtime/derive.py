"""Immutable LLY1 successor: real inherited Label layout, retained strings/PF/cache."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;PRIOR=HERE.parent/'scene_pane_packets_runtime';verify='--verify'in sys.argv;pins={}
def read(n):p=PRIOR/n;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();return p.read_text()
def write(n,t):
 p=HERE/n
 if verify:assert p.read_text()==t,p
 else:
  if p.exists():raise FileExistsError(p)
  p.write_text(t,encoding='utf-8',newline='\n')
for name in('owner.cpp','owner.hpp','fixture.cpp','fixture.hpp','test_fixture.cpp'):
 t=read(name).replace('ntgui_scene_pane_packets','ntgui_scene_label_layout')
 if name=='owner.hpp':
  t=t.replace('#include "../pane_mesh_native/mesh.hpp"','#include "../pane_mesh_native/mesh.hpp"\n#include "../label_layout_lifecycle_native/layout.hpp"')
  t=t.replace('DrawFailure,QueueFailure};','DrawFailure,QueueFailure,LabelFailure};')
  t=t.replace('const ntgui_scene_events::Services&) noexcept;', 'const ntgui_scene_events::Services&,network_font_native::Bytes font) noexcept;')
  t=t.replace(' OwnerStatus process(Id object)', ' OwnerStatus layout(Word entry,Id object,Value& result) noexcept;\n const ntgui_label_layout::State&label_state()const noexcept{return label_;}\n const Word*label_observation()const noexcept{return label_observation_;}\n OwnerStatus process(Id object)')
  t=t.replace(' ntgui_pane_frame::State pane_{};', ' network_font_native::Bytes font_{};ntgui_label_layout::State label_{};Word label_observation_[8]{};bool label_busy_=false;\n bool label_method(Word,Id,Value&);bool label_text(Id,ntgui_label_layout::Text&);static bool label_resize(void*,ntgui_label_layout::Object,std::int32_t,std::int32_t);\n ntgui_pane_frame::State pane_{};')
 if name=='owner.cpp':
  t=t.replace('const ntgui_scene_events::Services&resources) noexcept', 'const ntgui_scene_events::Services&resources,network_font_native::Bytes font) noexcept')
  t=t.replace(' if(runtime_)return OwnerStatus::AlreadyBound;', ' if(runtime_)return OwnerStatus::AlreadyBound;const auto fp=reinterpret_cast<std::uintptr_t>(font.data);if(!font.data||!font.size||font.size>4*1048576||font.size>UINTPTR_MAX-fp||overlap(this,sizeof(*this),font.data,font.size)||overlap(&s,sizeof s,font.data,font.size)||overlap(s.arena,s.arena_bytes,font.data,font.size))return OwnerStatus::InvalidBinding;')
  t=t.replace('overlap(&s,sizeof s,font.data,font.size)||overlap(s.arena,', 'overlap(&s,sizeof s,font.data,font.size)||overlap(&r,sizeof r,font.data,font.size)||overlap(s.arena,')
  t=t.replace(' runtime_=&r;storage_=&s;', ' font_=font;runtime_=&r;storage_=&s;')
  marker=' if(count==0&&(entry==0x166bac'
  assert t.count(marker)==1;t=t.replace(marker,' if(count==0&&(entry==0x154684||entry==0x154988)){Value ignored=0;return o.label_method(entry,object,ignored);}\n'+marker)
  extra='''bool Owner::label_text(Id id,ntgui_label_layout::Text&out){
 if(!id){out={};return true;}if(storage_->string_count>256)return fail(OwnerStatus::LabelFailure,0x152a00);
 for(Word i=0;i<storage_->string_count;++i){const auto&v=storage_->strings[i];if(v.live&&id>=v.image.id&&id-v.image.id<v.image.bytes){const auto off=id-v.image.id;const auto left=v.image.bytes-off;if(!v.image.data||left>4096)return fail(OwnerStatus::LabelFailure,0x152a00);out={id,{v.image.data+off,left}};return true;}}
 return fail(OwnerStatus::LabelFailure,0x152a00);
}
bool Owner::label_resize(void*u,ntgui_label_layout::Object object,std::int32_t width,std::int32_t height){
 auto&o=*static_cast<Owner*>(u);const Word entry=o.read(0x1c4294);if(o.status_!=OwnerStatus::Ok)return false;++o.label_observation_[4];const Word args[]={Word(width),Word(height)};const auto result=o.runtime_->execute(entry,object.id,args,2);return result==retained::Fault::Ok||o.fail(OwnerStatus::LabelFailure,o.runtime_->failure().entry);
}
bool Owner::label_method(Word entry,Id object,Value&out){
 if(status_!=OwnerStatus::Ok)return false;if(label_busy_){label_.status=ntgui_label_layout::Status::Reentrant;return fail(OwnerStatus::LabelFailure,entry);}label_busy_=true;struct Guard{bool&busy;~Guard(){busy=false;}}guard{label_busy_};
 if(entry!=0x154684&&entry!=0x154988&&entry!=0x15439c)return fail(OwnerStatus::UnsupportedMethod,entry);++label_observation_[2];label_observation_[5]=entry;label_observation_[6]=object;
 auto image=runtime_->find(object);if(!image.id||image.bytes<2528)return fail(OwnerStatus::LabelFailure,entry);
 if(entry==0x15439c&&!read(object+0x98)){const Word value=read(object+0x97c);out=(value&0x80000000u)?(0xffffffff00000000ull|value):value;return status_==OwnerStatus::Ok;}
 if(entry!=0x154988){const Word parent=read(0x1c4288);if(status_!=OwnerStatus::Ok)return false;if(parent!=0x1565f4)return fail(OwnerStatus::UnsupportedMethod,parent);++label_observation_[3];if(!primitive_method(parent,object))return false;}
 // Resolve actual live body only after the inherited method has completed.
 image=runtime_->find(object);const Id body=read(object+0x924);ntgui_label_layout::Text text;if(status_!=OwnerStatus::Ok||!label_text(body,text))return false;
 const ntgui_label_layout::Services services{this,nullptr,label_resize};ntgui_label_layout::Result result;
 const auto status=ntgui_label_layout::run(label_,services,0x154988,{image.id,image.data,image.bytes},font_,text,storage_->text_state,result);label_observation_[0]=Word(label_.status);label_observation_[1]=Word(label_.busy);
 if(status!=ntgui_label_layout::Status::Ok){label_observation_[7]=status==ntgui_label_layout::Status::MeasurementBoundary?0x152a00:0x154988;return fail(OwnerStatus::LabelFailure,label_observation_[7]);}
 if(entry==0x15439c){const Word value=read(object+0x97c);out=(value&0x80000000u)?(0xffffffff00000000ull|value):value;}return status_==OwnerStatus::Ok;
}
OwnerStatus Owner::layout(Word entry,Id object,Value&out) noexcept {if(!runtime_)return OwnerStatus::InvalidBinding;label_method(entry,object,out);return status_;}
'''
  t=t.replace('OwnerStatus Owner::process(Id object)',extra+'OwnerStatus Owner::process(Id object)')
 if name=='fixture.cpp':
  t=t.replace('out.word(w.storage.core_guard);','out.word(w.storage.core_guard);out.span(&w.storage.text_state,16);')
  t=t.replace('0,640,448,resources)', '0,640,448,resources,{font,font_bytes})')
  t=t.replace('0x31484d50','0x31594c4c').replace('w.owner.failed_entry()!=0x154684','w.owner.failed_entry()!=0x154590').replace('runtime.failure().entry!=0x154684','runtime.failure().entry!=0x154590').replace('p.completed_services!=6','p.completed_services!=7')
  marker=' const ntgui_packet_fan_render::Target target'
  assert t.count(marker)==1;t=t.replace(marker,''' const auto&ls=w.owner.label_state();const auto*lo=w.owner.label_observation();if(ls.status!=ntgui_label_layout::Status::Ok||ls.busy||lo[2]!=1||lo[3]!=1||lo[4]||lo[5]!=0x154684||lo[6]!=0x40082f0||lo[7])return 18;out.span(lo,32);
'''+marker)
 write(name,t)
report=dict(source_pins=pins,scope=__doc__);p=HERE/'derivation.json'
if verify:assert json.loads(p.read_text())==report
else:p.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print('label scene derivation verified'if verify else 'label scene derived')
