"""BTX1 successor: actual Bitmap draw/upload owners and owned texture memory."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;PRIOR=HERE.parent/'scene_bitmap_updates_runtime';verify='--verify'in sys.argv;pins={}
def write(n,t):
 p=HERE/n
 if verify:assert p.read_text()==t,p
 else:
  if p.exists():raise FileExistsError(p)
  p.write_text(t,encoding='utf-8',newline='\n')
for name in('owner.cpp','owner.hpp','fixture.cpp','fixture.hpp','test_fixture.cpp','paint_owner.cpp'):
 p=PRIOR/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();t=p.read_text().replace('ntgui_scene_bitmap_updates','ntgui_scene_bitmap_textures')
 if name=='owner.hpp':
  t=t.replace('#include "../bitmap_updates_native/update.hpp"','#include "../bitmap_updates_native/update.hpp"\n#include "../bitmap_draw_native/draw.hpp"\n#include "../bitmap_upload_native/upload.hpp"')
  t=t.replace('ntgui_packet_fan_render','ntgui_packet_texture_render').replace('../packet_fan_render_native/render.hpp','../packet_texture_render_native/render.hpp')
  old='ntgui_packet_texture_render::Status render(const ntgui_packet_texture_render::Target&t) noexcept{return ntgui_packet_texture_render::consume(render_,world_,0x6000010,t);}'
  new='ntgui_packet_texture_render::Status render(const ntgui_packet_texture_render::Images&i,const ntgui_packet_texture_render::Storage&v,const ntgui_packet_texture_render::Target&t) noexcept{return ntgui_packet_texture_render::consume(render_,world_,0x6000010,i,v,t);}'
  assert old in t;t=t.replace(old,new)
  t=t.replace(' const float*font_color()', ' const ntgui_bitmap_draw::State&bitmap_draw_state()const noexcept{return bitmap_draw_;}\n const ntgui_bitmap_upload::State&bitmap_upload_state()const noexcept{return bitmap_upload_;}\n const float*font_color()')
  t=t.replace(' float font_color_[4]',' ntgui_bitmap_draw::State bitmap_draw_{};ntgui_bitmap_upload::State bitmap_upload_{};bool bitmap_draw_method(Id);static bool bitmap_draw_invoke(void*,Word,Id);\n float font_color_[4]')
 if name=='owner.cpp':
  marker=' if(count==0&&entry==0x15dbbc)';assert marker in t;t=t.replace(marker,' if(count==0&&entry==0x15dac4)return o.bitmap_draw_method(object);\n'+marker)
  extra='''bool Owner::bitmap_draw_invoke(void*u,Word entry,Id object){auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 if(entry==0x171828)return o.append(object);
 if(entry==0x14d678||entry==0x14d5bc||entry==0x1564e4)return entry==0x1564e4?o.primitive_paint_method(object):o.draw_method(entry,object);
 const auto image=o.runtime_->find(object);
 if(entry==0x15e030||entry==0x15e110){const auto s=ntgui_bitmap_upload::run(o.bitmap_upload_,entry,{image.id,image.data,image.bytes});return s==ntgui_bitmap_upload::Status::Ok||o.fail(OwnerStatus::DrawFailure,o.bitmap_upload_.failed_at);}
 if(entry==0x15eaf4){const ntgui_bitmap_updates::Services api{&o,primitive_resolve,bitmap_invoke};const auto s=ntgui_bitmap_updates::run(o.bitmap_,api,entry,{image.id,image.data,image.bytes});return s==ntgui_bitmap_updates::Status::Ok||o.fail(OwnerStatus::DrawFailure,o.bitmap_.failed_at);}
 return o.fail(OwnerStatus::UnsupportedMethod,entry);
}
bool Owner::bitmap_draw_method(Id object){const auto image=runtime_->find(object);const ntgui_bitmap_draw::Services api{this,primitive_resolve,bitmap_draw_invoke};const auto s=ntgui_bitmap_draw::run(bitmap_draw_,api,{image.id,image.data,image.bytes});return s==ntgui_bitmap_draw::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::DrawFailure,bitmap_draw_.failed_at);}
'''
  t=t.replace('OwnerStatus Owner::process(Id object)',extra+'OwnerStatus Owner::process(Id object)')
 if name=='fixture.cpp':
  t=t.replace('Owner owner;alignas(16)','Owner owner;alignas(16)std::uint8_t vram[4194304]{},resident[131072]{},scratch[4194304]{},scratch_resident[131072]{};alignas(16)')
  t=t.replace('0x31554d42','0x31585442')
  t=t.replace('if(processed==OwnerStatus::Ok||','(void)processed;if(')
  start=t.index(' const ntgui_packet_fan_render::Target target');end=t.index('return out.okay?0:9;',start)
  t=t[:start]+''' const auto&bd=w.owner.bitmap_draw_state();const Word drawn[]={Word(bd.status),bd.failed_at,bd.completed_services,Word(bd.busy)};out.span(drawn,16);
 const auto&bu=w.owner.bitmap_upload_state();const Word uploaded[]={Word(bu.status),bu.failed_at,bu.writes,Word(bu.busy)};out.span(uploaded,16);
 const ntgui_packet_texture_render::Target target{w.pixels,sizeof w.pixels,640,448,2560};const ntgui_packet_texture_render::Source source{0x1b8e10,icons,icons_bytes};const ntgui_packet_texture_render::Images images{&source,1};const ntgui_packet_texture_render::Storage memory{{w.vram,sizeof w.vram},{w.resident,sizeof w.resident},{w.scratch,sizeof w.scratch},{w.scratch_resident,sizeof w.scratch_resident}};
 if(w.owner.render(images,memory,target)!=ntgui_packet_texture_render::Status::Ok)return 12;const auto&r=w.owner.render_state();
 const Word rendered[]={Word(r.status),r.failed_at,r.calls,r.gif_tags,r.registers,r.triangles,r.degenerate,Word(r.pixels),Word(r.pixels>>32),r.context.origin_x16,r.context.origin_y16,Word(r.rgbaq),r.uploads,Word(r.uploaded_pixels),Word(r.uploaded_pixels>>32),Word(r.texture_taps),Word(r.texture_taps>>32),Word(r.covered_pixels),Word(r.covered_pixels>>32),r.transfer_words,r.transfer_done,0,0,0};out.span(rendered,sizeof rendered);out.span(w.pixels,sizeof w.pixels);out.span(w.vram,sizeof w.vram);out.span(w.resident,sizeof w.resident);'''+t[end:]
 if name=='test_fixture.cpp':t=t.replace('8*1024*1024','16*1024*1024').replace('scene Bitmap updates:', 'scene Bitmap textures:')
 if name=='fixture.hpp':t=t.replace('// scene. Queues original Core/context packets; class-specific drawing is pending.','// scene. Includes original Bitmap upload/draw packets and texture ownership.')
 write(name,t)
r=dict(source_pins=pins,scope=__doc__);p=HERE/'derivation.json'
if verify:assert json.loads(p.read_text())==r
else:p.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8',newline='\n')
print('Bitmap texture scene derivation verified'if verify else 'Bitmap texture scene derived')
