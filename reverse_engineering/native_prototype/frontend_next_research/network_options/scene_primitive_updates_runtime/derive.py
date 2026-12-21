"""BUP1 successor; real reached updates and command queue outside glyph IDs."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;PRIOR=BASE/'scene_render_runtime_native';verify='--verify'in sys.argv;pins={}
def read(n):p=PRIOR/n;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();return p.read_text()
def write(n,t):
 p=HERE/n
 if verify:assert p.read_text()==t,p
 else:
  if p.exists():raise FileExistsError(p)
  p.write_text(t,encoding='utf-8',newline='\n')
def replace(t):return t.replace('ntgui_scene_render','ntgui_scene_primitive_updates').replace('0x5000000','0x6000000').replace('0x5000010','0x6000010')
h=replace(read('owner.hpp')).replace('#include "../widget_draw_native/draw.hpp"','#include "../widget_draw_native/draw.hpp"\n#include "../primitive_updates_native/update.hpp"')
h=h.replace('const ntgui_widget_draw::State&draw_state()', 'const ntgui_primitive_updates::State&primitive_state()const noexcept{return primitive_;}\n const ntgui_widget_draw::State&draw_state()')
h=h.replace('bool draw_method(Word,Id);','ntgui_primitive_updates::State primitive_{};\n bool primitive_method(Word,Id);static bool primitive_resolve(void*,Id,Word,Word&);static bool primitive_invoke(void*,ntgui_primitive_updates::Engine&,Word,Id,const Value*,std::size_t);\n bool draw_method(Word,Id);')
write('owner.hpp',h)
c=replace(read('owner.cpp'));at=c.index('OwnerStatus Owner::process(')
c=c[:at]+'''bool Owner::primitive_resolve(void*u,Id klass,Word slot,Word&entry){auto&o=*static_cast<Owner*>(u);entry=o.read(klass+slot);return o.status_==OwnerStatus::Ok;}
bool Owner::primitive_invoke(void*u,ntgui_primitive_updates::Engine&,Word entry,Id object,const Value*args,std::size_t count){
 auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 if(count==0){const auto status=o.update_owner_.update(entry,object);return status==ntgui_scene_updates::Status::Ok||o.fail(OwnerStatus::UpdateFailure,o.update_owner_.failed_entry());}
 if(count!=2||(entry!=0x14cba8&&entry!=0x14cc54))return o.fail(OwnerStatus::UnsupportedMethod,entry);
 Word values[2];for(unsigned i=0;i<2;++i){values[i]=Word(args[i]);const Value sign=(values[i]&0x80000000u)?(0xffffffff00000000ull|values[i]):values[i];if(args[i]!=values[i]&&args[i]!=sign)return o.fail(OwnerStatus::UnsupportedMethod,entry);}
 const auto status=o.runtime_->execute(entry,object,values,2);return status==retained::Fault::Ok||o.fail(OwnerStatus::UpdateFailure,o.runtime_->failure().entry);
}
bool Owner::primitive_method(Word entry,Id object){
 const auto image=runtime_->find(object);const ntgui_primitive_updates::Services api{this,primitive_resolve,primitive_invoke};const auto status=ntgui_primitive_updates::run(primitive_,api,entry,{image.id,image.data,image.bytes});return status==ntgui_primitive_updates::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::UpdateFailure,primitive_.failed_at);
}
'''+c[at:]
c=c.replace('if(entry==0x171828&&count==0)return o.append(object);\n if(count==0', 'if(entry==0x171828&&count==0)return o.append(object);\n if(count==0&&(entry==0x1623b8||entry==0x1565f4||entry==0x1569e0||entry==0x1569f4||entry==0x156a58||entry==0x1629fc||entry==0x162a50))return o.primitive_method(entry,object);\n if(count==0')
write('owner.cpp',c)
p=replace(read('probe_original.py')).replace('0x1564e4,0x1565f4,0x1621bc,0x1623b8,','0x1564e4,0x1621bc,').replace('0x5000004','0x6000004').replace('0x5000008','0x6000008')
write('probe_original.py',p)
for n in('fixture.cpp','fixture.hpp','test_fixture.cpp'):
 t=replace(read(n)).replace('0x31444e52','0x31505542').replace('0x1623b8','0x1621bc').replace('scene render:','scene primitive updates:')
 if n=='fixture.cpp':t=t.replace(' const ntgui_packet_render::Target target', ' const auto&p=w.owner.primitive_state();if(p.status!=ntgui_primitive_updates::Status::Ok||p.failed_at||p.completed_services!=5||p.depth||p.busy)return 13;const Word updated[]={Word(p.status),p.failed_at,p.completed_services,p.depth,Word(p.busy),0,0,0};out.span(updated,sizeof updated);\n const ntgui_packet_render::Target target')
 write(n,t)
report=dict(source_pins=pins,scope=__doc__)
p=HERE/'derivation.json'
if verify:assert json.loads(p.read_text())==report
else:p.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print('BUP1 derivation verified'if verify else 'BUP1 derived')
