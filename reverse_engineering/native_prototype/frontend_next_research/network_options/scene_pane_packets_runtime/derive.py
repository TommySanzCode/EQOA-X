"""Immutable PMH1 successor: actual Pane updates/submission before Label boundary."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;PRIOR=BASE/'scene_button_draw_runtime';verify='--verify'in sys.argv;pins={}
def read(n):p=PRIOR/n;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();return p.read_text()
def write(n,t):
 p=HERE/n
 if verify:assert p.read_text()==t,p
 else:
  if p.exists():raise FileExistsError(p)
  p.write_text(t,encoding='utf-8',newline='\n')
for name in('owner.cpp','owner.hpp','fixture.cpp','fixture.hpp','test_fixture.cpp'):
 t=read(name).replace('ntgui_scene_button_draw','ntgui_scene_pane_packets').replace('ntgui_packet_render','ntgui_packet_fan_render')
 if name=='owner.hpp':
  t=t.replace('../packet_render_native/render.hpp','../packet_fan_render_native/render.hpp')
  t=t.replace('#include "../button_draw_native/draw.hpp"','#include "../button_draw_native/draw.hpp"\n#include "../pane_frame_native/frame.hpp"\n#include "../pane_mesh_native/mesh.hpp"')
  t=t.replace(' const ntgui_button_draw::State&button_state()', ' const ntgui_pane_frame::State&pane_state()const noexcept{return pane_;}\n const ntgui_pane_mesh::State&mesh_state()const noexcept{return mesh_;}\n const ntgui_button_draw::State&button_state()')
  t=t.replace(' ntgui_primitive_updates::State primitive_{};', ' ntgui_pane_frame::State pane_{};ntgui_pane_mesh::State mesh_{};\n bool pane_method(Word,Id);static bool pane_invoke(void*,ntgui_pane_frame::Engine&,Word,Id);\n ntgui_primitive_updates::State primitive_{};')
 if name=='owner.cpp':
  marker='regions_[count++]={0x10e4778,reinterpret_cast<std::uint8_t*>(&queue_id_),4};'
  assert t.count(marker)==1;t=t.replace(marker,marker+'regions_[count++]={0x10cd6d0,reinterpret_cast<std::uint8_t*>(s.core_table),sizeof s.core_table};regions_[count++]={0x502eac,reinterpret_cast<std::uint8_t*>(&s.core_guard),4};')
  marker=' if(count==0&&entry==0x1621bc)'
  assert t.count(marker)==1;t=t.replace(marker,' if(count==0&&(entry==0x166bac||entry==0x1669c8))return o.pane_method(entry,object);\n'+marker)
  extra='''bool Owner::pane_invoke(void*u,ntgui_pane_frame::Engine&,Word entry,Id object){
 auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 if(entry==0x1565f4)return o.primitive_method(entry,object);
 if(entry==0x14d678||entry==0x14d5bc)return o.draw_method(entry,object);
 if(entry==0x171828)return o.append(object);
 if(entry==0x167e6c||entry==0x169950){const auto image=o.runtime_->find(object);const ntgui_pane_mesh::Resources resources{o.storage_->core_table,eqoa_core_resources::TableWords};const auto status=ntgui_pane_mesh::run(o.mesh_,resources,entry,{image.id,image.data,image.bytes});return status==ntgui_pane_mesh::Status::Ok||o.fail(OwnerStatus::UpdateFailure,o.mesh_.failed_at);}
 return o.fail(OwnerStatus::UnsupportedMethod,entry);
}
bool Owner::pane_method(Word entry,Id object){
 const auto image=runtime_->find(object);const ntgui_pane_frame::Services api{this,primitive_resolve,pane_invoke};const auto status=ntgui_pane_frame::run(pane_,api,entry,{image.id,image.data,image.bytes});return status==ntgui_pane_frame::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::UpdateFailure,pane_.failed_at);
}
'''
  t=t.replace('OwnerStatus Owner::process(Id object)',extra+'OwnerStatus Owner::process(Id object)')
 if name=='fixture.cpp':
  t=t.replace('out.span(w.owner.queue_tags(),8192);','out.span(w.owner.queue_tags(),8192);out.span(w.storage.core_table,sizeof w.storage.core_table);out.word(w.storage.core_guard);')
  t=t.replace('0x31524442','0x31484d50').replace('w.owner.failed_entry()!=0x166bac','w.owner.failed_entry()!=0x154684').replace('runtime.failure().entry!=0x166bac','runtime.failure().entry!=0x154684')
  t=t.replace('p.completed_services!=5','p.completed_services!=6').replace('b.completed_services!=1','b.completed_services!=2')
  marker=' const ntgui_packet_fan_render::Target target'
  assert t.count(marker)==1
  t=t.replace(marker,''' const auto&pn=w.owner.pane_state();if(pn.status!=ntgui_pane_frame::Status::Ok||pn.failed_at||pn.completed_services!=13||pn.depth||pn.busy)return 16;const Word pane[]={Word(pn.status),pn.failed_at,pn.completed_services,pn.depth,Word(pn.busy),0,0,0};out.span(pane,sizeof pane);
 const auto&ms=w.owner.mesh_state();if(ms.status!=ntgui_pane_mesh::Status::Ok||ms.failed_at||ms.color_writes!=112||ms.coordinate_writes!=210||ms.copied_bytes!=4496)return 17;const Word mesh[]={Word(ms.status),ms.failed_at,ms.color_writes,ms.coordinate_writes,ms.copied_bytes,0};out.span(mesh,sizeof mesh);
'''+marker)
 write(name,t)
report=dict(source_pins=pins,scope=__doc__);p=HERE/'derivation.json'
if verify:assert json.loads(p.read_text())==report
else:p.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print('pane scene derivation verified'if verify else 'pane scene derived')
