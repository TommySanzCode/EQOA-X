"""LPD1 successor: real Label/Primitive paint, configured PFont color and empty text calls."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;PRIOR=HERE.parent/'scene_label_layout_runtime';verify='--verify'in sys.argv;pins={}
def write(n,t):
 p=HERE/n
 if verify:assert p.read_text()==t,p
 else:
  if p.exists():raise FileExistsError(p)
  p.write_text(t,encoding='utf-8',newline='\n')
for name in('owner.cpp','owner.hpp','fixture.cpp','fixture.hpp','test_fixture.cpp'):
 p=PRIOR/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();t=p.read_text().replace('ntgui_scene_label_layout','ntgui_scene_label_paint')
 if name=='owner.hpp':
  t=t.replace(' OwnerStatus layout(Word entry,Id object,Value& result) noexcept;', ' OwnerStatus layout(Word entry,Id object,Value& result) noexcept;\n OwnerStatus paint(Word entry,Id object) noexcept;')
  t=t.replace('#include "../label_layout_lifecycle_native/layout.hpp"','#include "../label_layout_lifecycle_native/layout.hpp"\n#include "../label_paint_native/paint.hpp"\n#include "../primitive_paint_native/paint.hpp"')
  t=t.replace(' const ntgui_label_layout::State&label_state()', ' const float*font_color()const noexcept{return font_color_;}\n const Word*text_observation()const noexcept{return text_observation_;}\n const ntgui_label_paint::State&paint_state()const noexcept{return paint_;}\n const ntgui_primitive_paint::State&primitive_paint_state()const noexcept{return primitive_paint_;}\n const ntgui_label_layout::State&label_state()')
  t=t.replace(' network_font_native::Bytes font_{};', ' float font_color_[4]{1,1,1,1};Word text_observation_[4]{};ntgui_label_paint::State paint_{};ntgui_label_paint::Scratch paint_scratch_{};ntgui_primitive_paint::State primitive_paint_{};\n bool paint_method(Word,Id);bool primitive_paint_method(Id);bool text_method(Word,Id);bool text_submit(Id,float,Word,Word,Word,Word);static bool paint_color(void*,const std::uint8_t*,std::size_t);static bool paint_invoke(void*,Word,Id);static bool primitive_paint_invoke(void*,Word,Id);\n network_font_native::Bytes font_{};')
 if name=='owner.cpp':
  t=t.replace('OwnerStatus Owner::process(Id object)', 'OwnerStatus Owner::paint(Word entry,Id object) noexcept {if(!runtime_)return OwnerStatus::InvalidBinding;paint_method(entry,object);return status_;}\nOwnerStatus Owner::process(Id object)')
  t=t.replace(' if(count==0&&(entry==0x154684', ' if(count==0&&(entry==0x154590||entry==0x154660))return o.paint_method(entry,object);\n if(count==0&&(entry==0x154684')
 if name=='fixture.cpp':
  t=t.replace('out.span(&w.storage.text_state,16);','out.span(&w.storage.text_state,16);out.span(w.owner.font_color(),16);')
  t=t.replace('0x31594c4c','0x3144504c')
  start=t.index(' if(w.owner.process(rootId)');end=t.index('\n snapshot(w,out);',start)
  t=t[:start]+''' const auto processed=w.owner.process(rootId);if(processed==OwnerStatus::Ok||w.owner.pump_state().status!=Status::Ok||w.owner.pump_state().popped!=50||get(root,0x19a0)!=0)return 8;
'''+t[end:]
  # First discovery records real counters; seal only after source/target checks.
  for a,b in [('if(p.status!=ntgui_primitive_updates::Status::Ok||p.failed_at||p.completed_services!=7||p.depth||p.busy)return 13;',''),('if(b.status!=ntgui_button_draw::Status::ServiceFailure||b.failed_at!=0x14c778||b.completed_services!=2||b.busy)return 15;',''),('if(pn.status!=ntgui_pane_frame::Status::Ok||pn.failed_at||pn.completed_services!=13||pn.depth||pn.busy)return 16;',''),('if(ms.status!=ntgui_pane_mesh::Status::Ok||ms.failed_at||ms.color_writes!=112||ms.coordinate_writes!=210||ms.copied_bytes!=4496)return 17;',''),('if(ls.status!=ntgui_label_layout::Status::Ok||ls.busy||lo[2]!=1||lo[3]!=1||lo[4]||lo[5]!=0x154684||lo[6]!=0x40082f0||lo[7])return 18;','')]:assert a in t;t=t.replace(a,b)
  t=t.replace('const auto&ls=w.owner.label_state();','')
  marker=' const ntgui_packet_fan_render::Target target';t=t.replace(marker,''' const auto&paint=w.owner.paint_state();const auto&pp=w.owner.primitive_paint_state();const Word painted[]={Word(paint.status),paint.failed_at,paint.completed_services,Word(paint.busy),Word(pp.status),pp.failed_at,pp.completed_services,Word(pp.busy)};out.span(painted,32);out.span(w.owner.text_observation(),16);
'''+marker)
 write(name,t)
p=HERE/'derivation.json';r=dict(source_pins=pins,scope=__doc__)
if verify:assert json.loads(p.read_text())==r
else:p.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8',newline='\n')
print('paint scene derivation verified'if verify else 'paint scene derived')
