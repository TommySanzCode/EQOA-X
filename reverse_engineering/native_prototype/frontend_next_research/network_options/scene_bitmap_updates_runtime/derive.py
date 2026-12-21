"""BMU1 successor: actual Bitmap dirty/color/geometry/UV in retained normal frame."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;PRIOR=HERE.parent/'scene_label_paint_runtime';verify='--verify'in sys.argv;pins={}
def write(n,t):
 p=HERE/n
 if verify:assert p.read_text()==t,p
 else:
  if p.exists():raise FileExistsError(p)
  p.write_text(t,encoding='utf-8',newline='\n')
for name in('owner.cpp','owner.hpp','fixture.cpp','fixture.hpp','test_fixture.cpp','paint_owner.cpp'):
 p=PRIOR/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();t=p.read_text().replace('ntgui_scene_label_paint','ntgui_scene_bitmap_updates')
 if name=='owner.hpp':
  t=t.replace('#include "../primitive_paint_native/paint.hpp"','#include "../primitive_paint_native/paint.hpp"\n#include "../bitmap_updates_native/update.hpp"')
  t=t.replace(' const float*font_color()', ' const ntgui_bitmap_updates::State&bitmap_state()const noexcept{return bitmap_;}\n const float*font_color()')
  t=t.replace(' float font_color_[4]', ' ntgui_bitmap_updates::State bitmap_{};bool bitmap_method(Id);static bool bitmap_invoke(void*,Word,Id);\n float font_color_[4]')
 if name=='owner.cpp':
  marker=' if(count==0&&(entry==0x154590';assert marker in t;t=t.replace(marker,' if(count==0&&entry==0x15dbbc)return o.bitmap_method(object);\n'+marker)
  extra='''bool Owner::bitmap_invoke(void*u,Word entry,Id object){auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;if(entry==0x1565f4)return o.primitive_method(entry,object);return o.fail(OwnerStatus::UnsupportedMethod,entry);}
bool Owner::bitmap_method(Id object){const auto image=runtime_->find(object);const ntgui_bitmap_updates::Services api{this,primitive_resolve,bitmap_invoke};const auto status=ntgui_bitmap_updates::run(bitmap_,api,0x15dbbc,{image.id,image.data,image.bytes});return status==ntgui_bitmap_updates::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::UpdateFailure,bitmap_.failed_at);}
'''
  t=t.replace('OwnerStatus Owner::process(Id object)',extra+'OwnerStatus Owner::process(Id object)')
 if name=='fixture.cpp':
  t=t.replace('0x3144504c','0x31554d42')
  marker=' const ntgui_packet_fan_render::Target target';assert marker in t;t=t.replace(marker,''' const auto&bm=w.owner.bitmap_state();const Word bitmap[]={Word(bm.status),bm.failed_at,bm.completed_services,bm.color_writes,bm.coordinate_writes,bm.uv_writes,Word(bm.busy),0};out.span(bitmap,32);
'''+marker)
 if name=='test_fixture.cpp':t=t.replace('scene primitive updates:', 'scene Bitmap updates:')
 write(name,t)
p=HERE/'derivation.json';r=dict(source_pins=pins,scope=__doc__)
if verify:assert json.loads(p.read_text())==r
else:p.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8',newline='\n')
print('Bitmap scene derivation verified'if verify else 'Bitmap scene derived')
