"""RND1 successor: actual command storage/append and bounded packet rendering."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;PRIOR=BASE/'scene_draw_runtime_native';verify='--verify'in sys.argv;pins={}
def read(n):p=PRIOR/n;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();return p.read_text()
def write(n,t):
 p=HERE/n
 if verify:assert p.read_text()==t,p
 else:
  if p.exists():raise FileExistsError(p)
  p.write_text(t,encoding='utf-8',newline='\n')
h=read('owner.hpp').replace('#include "../widget_draw_native/draw.hpp"','#include "../widget_draw_native/draw.hpp"\n#include "../draw_queue_native/queue.hpp"\n#include "../packet_render_native/render.hpp"').replace('ntgui_scene_draw','ntgui_scene_render')
h=h.replace('ResourceFailure,DrawFailure};','ResourceFailure,DrawFailure,QueueFailure};')
h=h.replace('const ntgui_widget_draw::State&draw_state()', 'ntgui_packet_render::Status render(const ntgui_packet_render::Target&t) noexcept{return ntgui_packet_render::consume(render_,world_,0x5000010,t);}\n const ntgui_packet_render::State&render_state()const noexcept{return render_;}\n const Word*queue_record()const noexcept{return queue_record_;}\n const Word*queue_tags()const noexcept{return queue_tags_;}\n const ntgui_widget_draw::State&draw_state()')
h=h.replace('const Word*queue_record()', 'Word queue_id()const noexcept{return queue_id_;}\n const Word*queue_record()')
h=h.replace('Region regions_[31]{}','Word queue_record_[3]{},queue_id_=0x5000000;alignas(16)Word queue_tags_[2048]{};ntgui_draw_queue::State queue_{};ntgui_packet_render::State render_{};Region regions_[34]{}')
h=h.replace('bool draw_method(Word,Id);','bool draw_method(Word,Id);bool append(Id);')
write('owner.hpp',h)
c=read('owner.cpp').replace('ntgui_scene_draw','ntgui_scene_render')
c=c.replace('world_={regions_,count};','queue_record_[0]=queue_record_[1]=0x5000010;queue_record_[2]=sizeof(queue_tags_)/16-1;queue_tags_[0]=0x70000000;regions_[count++]={0x5000000,reinterpret_cast<std::uint8_t*>(queue_record_),sizeof queue_record_};regions_[count++]={0x5000010,reinterpret_cast<std::uint8_t*>(queue_tags_),sizeof queue_tags_};regions_[count++]={0x10e4778,reinterpret_cast<std::uint8_t*>(&queue_id_),4};world_={regions_,count};')
c=c.replace('if(entry==0x171828||entry==0x14b628)', 'if(entry==0x171828&&count==0)return o.append(object);if(entry==0x14b628)')
c=c.replace('if(entry==0x171828||entry==0x14b628||count)', 'if(entry==0x171828&&count==0)return o.append(object);if(entry==0x14b628||count)')
c=c.replace('if(count==0&&(entry==0x14fcfc', 'if(entry==0x171828&&count==0)return o.append(object);\n if(count==0&&(entry==0x14fcfc')
at=c.index('OwnerStatus Owner::process(')
c=c[:at]+'''bool Owner::append(Id packet){
 ntgui_draw_queue::Observation observed;const auto status=ntgui_draw_queue::run(queue_,world_,0x171828,packet,observed);
 if(status!=ntgui_draw_queue::Status::Ok)return fail(OwnerStatus::QueueFailure,queue_.failed_at);
 if(packet&&!observed.appended)return fail(OwnerStatus::QueueFailure,0x171828);return true;
}
'''+c[at:]
write('owner.cpp',c)
p=read('probe_original.py').replace("super().__init__({0x171828,", "super().__init__({0x1564e4,0x1565f4,0x1621bc,0x1623b8,0x154590,0x154684,0x1669c8,0x166bac,0x15dac4,0x15dbbc,")
p=p.replace('Original normal-frame probe through Shell/Core draw, stopping at actual GPU.','Original normal-frame prefix through actual command queue, stopping before missing class methods.')
p=p.replace('for at,v in((0x502f00,0),', 'm.store(0x10e4778,4,0x5000000);m.store(0x5000000,4,0x5000010);m.store(0x5000004,4,0x5000010);m.store(0x5000008,4,511);m.zero(0x5000010,8192);m.store(0x5000010,4,0x70000000)\n for at,v in((0x502f00,0),')
p=p.replace("dest=HERE/f'probe_{font}.bin';dest.write_bytes(final)","final+=b''.join(struct.pack('<I',m.load(at,4))for at in(0x10e4778,0x5000000,0x5000004,0x5000008))+bytes(m.memory[0x5000010+i]for i in range(8192))\n dest=HERE/f'probe_{font}.bin';dest.write_bytes(final)")
p=p.replace("unique_fetched_words=len(m.words)","queued_calls=(m.load(0x5000004,4)-0x5000010)//16,unique_fetched_words=len(m.words)")
write('probe_original.py',p)
f=read('fixture.cpp').replace('ntgui_scene_draw','ntgui_scene_render').replace('0x31444853','0x31444e52')
f=f.replace('Owner owner;','Owner owner;alignas(16)std::uint8_t pixels[640*448*4]{};')
f=f.replace('out.span(w.arena,w.storage.arena_used);','out.span(w.arena,w.storage.arena_used);out.word(w.owner.queue_id());out.span(w.owner.queue_record(),12);out.span(w.owner.queue_tags(),8192);')
f=f.replace('w.owner.process(rootId)!=OwnerStatus::UnsupportedMethod||w.owner.failed_entry()!=0x171828','w.owner.process(rootId)!=OwnerStatus::UpdateFailure||w.owner.failed_entry()!=0x1623b8')
f=f.replace('||runtime.failure().fault!=retained::Fault::Ok','||runtime.failure().entry!=0x1623b8')
f=f.replace('snapshot(w,out);return out.okay?0:9;','''snapshot(w,out);
 const ntgui_packet_render::Target target{w.pixels,sizeof w.pixels,640,448,2560};if(w.owner.render(target)!=ntgui_packet_render::Status::Ok)return 12;const auto&r=w.owner.render_state();
 const Word rendered[]={Word(r.status),r.failed_at,r.calls,r.gif_tags,r.registers,r.triangles,r.degenerate,Word(r.pixels),Word(r.pixels>>32),r.context.origin_x16,r.context.origin_y16,Word(r.rgbaq)};out.span(rendered,sizeof rendered);out.span(w.pixels,sizeof w.pixels);return out.okay?0:9;''')
write('fixture.cpp',f)
for name in('fixture.hpp','test_fixture.cpp'):
 t=read(name).replace('ntgui_scene_draw','ntgui_scene_render').replace('scene draw:','scene render:').replace('stops before packet submission','consumes actual command packets').replace('Stops before inherited packet submission; no fabricated renderer.','Queues original Core/context packets; class-specific drawing is pending.')
 write(name,t)
report=dict(source_pins=pins,scope=__doc__)
p=HERE/'derivation.json'
if verify:assert json.loads(p.read_text())==report
else:p.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print('RND1 derivation verified'if verify else 'RND1 derived')
