"""Immutable successor: reached Button1621bc uses real inherited/child owners."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;PRIOR=BASE/'scene_primitive_updates_runtime';ALIGNED=BASE/'scene_primitive_updates_aligned_runtime';verify='--verify'in sys.argv;pins={}
def read(folder,n):
 p=folder/n;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();return p.read_text()
def write(n,t):
 p=HERE/n
 if verify:assert p.read_text()==t,p
 else:
  if p.exists():raise FileExistsError(p)
  p.write_text(t,encoding='utf-8',newline='\n')
for name in('owner.cpp','owner.hpp'):
 t=read(PRIOR,name).replace('ntgui_scene_primitive_updates','ntgui_scene_button_draw')
 if name=='owner.hpp':
  t=t.replace('#include "../primitive_updates_native/update.hpp"','#include "../primitive_updates_native/update.hpp"\n#include "../button_draw_native/draw.hpp"')
  t=t.replace(' const ntgui_widget_draw::State&draw_state()', ' const ntgui_button_draw::State&button_state()const noexcept{return button_;}\n const ntgui_widget_draw::State&draw_state()')
  t=t.replace(' ntgui_primitive_updates::State primitive_{};', ' ntgui_primitive_updates::State primitive_{};ntgui_button_draw::State button_{};ntgui_button_draw::Scratch button_scratch_{};\n bool button_method(Id);static bool button_properties(void*,Id,const ntgui_button_draw::Property*,std::size_t);static bool button_invoke(void*,Word,Id);')
 else:
  marker=' if(count==0&&(entry==0x1623b8'
  assert t.count(marker)==1;t=t.replace(marker,' if(count==0&&entry==0x1621bc)return o.button_method(object);\n'+marker)
  marker='OwnerStatus Owner::process(Id object)'
  assert t.count(marker)==1
  extra='''bool Owner::button_properties(void*u,Id object,const ntgui_button_draw::Property*properties,std::size_t count){
 auto&o=*static_cast<Owner*>(u);if(count>3)return o.fail(OwnerStatus::UnsupportedMethod,0x14c93c);ntgui_bitmap_factory::Property requests[3]{};
 for(std::size_t i=0;i<count;++i){const auto&p=properties[i];requests[i]={p.key,p.value,p.color,p.bytes};}
 std::uint64_t ignored=0;const auto status=o.runtime_->properties(object,requests,count,ignored);return status==retained::Fault::Ok||o.fail(OwnerStatus::UpdateFailure,o.runtime_->failure().entry);
}
bool Owner::button_invoke(void*u,Word entry,Id object){
 auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 if(entry==0x14c778){if(!o.frame_engine_)return o.fail(OwnerStatus::UnsupportedMethod,entry);return o.frame_engine_->execute(entry,object);}
 if(entry==0x14d678||entry==0x14d5bc||entry==0x14fcfc||entry==0x14fd98)return o.draw_method(entry,object);
 return o.fail(OwnerStatus::UnsupportedMethod,entry);
}
bool Owner::button_method(Id object){
 const auto image=runtime_->find(object);const ntgui_button_draw::Services api{this,primitive_resolve,button_properties,button_invoke};
 const auto status=ntgui_button_draw::run(button_,button_scratch_,api,{image.id,image.data,image.bytes});return status==ntgui_button_draw::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::DrawFailure,button_.failed_at);
}
'''
  t=t.replace(marker,extra+marker)
 write(name,t)
for name in('fixture.cpp','fixture.hpp','test_fixture.cpp','probe_original.py'):
 t=read(ALIGNED,name).replace('ntgui_scene_primitive_updates','ntgui_scene_button_draw')
 if name=='fixture.cpp':
  t=t.replace('#include "../scene_primitive_updates_runtime/owner.hpp"','#include "owner.hpp"').replace('0x31505542','0x31524442')
  t=t.replace('w.owner.failed_entry()!=0x1621bc','w.owner.failed_entry()!=0x166bac').replace('runtime.failure().entry!=0x1621bc','runtime.failure().entry!=0x166bac')
  t=t.replace(' const ntgui_packet_render::Target target', ' const auto&b=w.owner.button_state();if(b.status!=ntgui_button_draw::Status::ServiceFailure||b.failed_at!=0x14c778||b.completed_services!=1||b.busy)return 15;const Word button[]={Word(b.status),b.failed_at,b.completed_services,Word(b.busy)};out.span(button,sizeof button);\n const ntgui_packet_render::Target target')
 if name=='probe_original.py':
  t=t.replace('0x1564e4,0x1621bc,','0x1564e4,')
  t=t.replace('class Machine(integer.Machine):', '''class Machine(integer.Machine):
 def plain(self,w):
  op=w>>26
  if op not in(0x1a,0x1b,0x2c,0x2d):return super().plain(w)
  # Only the observed fully aligned LDL/LDR/SDL/SDR pair endpoints are
  # supported. Do not infer general unaligned instructions from these cases.
  rs=w>>21&31;rt=w>>16&31;imm=integer.signed(w&65535,16);a=(self.r[rs]+imm)&0xffffffff
  self.steps+=1
  if op in(0x1a,0x2c):assert a&7==7,(hex(self.pc),hex(a));a-=7
  else:assert a&7==0,(hex(self.pc),hex(a))
  if op in(0x1a,0x1b):self.r[rt]=self.load(a,8)
  else:self.store(a,8,self.r[rt])
  self.r[0]=0''')
 write(name,t)
report=dict(source_pins=pins,scope=__doc__);p=HERE/'derivation.json'
if verify:assert json.loads(p.read_text())==report
else:p.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print('button scene derivation verified'if verify else 'button scene derived')
