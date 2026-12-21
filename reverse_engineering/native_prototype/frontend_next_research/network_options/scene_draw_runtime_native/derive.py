"""New SHD1 owner/fixture; preserve the sealed PMP1 source and execution inputs."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;PRIOR=BASE/'scene_pump_runtime_native';verify='--verify'in sys.argv;pins={}
def read(name):
 p=PRIOR/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();return p.read_text()
def write(name,text):
 p=HERE/name
 if verify:assert p.read_text()==text,p
 else:
  if p.exists():raise FileExistsError(p)
  p.write_text(text,encoding='utf-8',newline='\n')
h=read('owner.hpp').replace('#include "pump.hpp"','#include "../scene_pump_runtime_native/pump.hpp"\n#include "../widget_draw_native/draw.hpp"').replace('namespace eqoa::ntgui_scene_pump {','namespace eqoa::ntgui_scene_draw {\nusing namespace ntgui_scene_pump;')
h=h.replace('ResourceFailure};','ResourceFailure,DrawFailure};').replace('const State&pump_state()', 'const ntgui_widget_draw::State&draw_state()const noexcept{return draw_;}\n const Word*draw_globals()const noexcept{return raster_;}\n const State&pump_state()')
h=h.replace('Region regions_[29]{}','Word raster_[3]{};Region regions_[31]{}').replace('bool fail(OwnerStatus,Word);','ntgui_widget_draw::State draw_{};ntgui_widget_draw::Engine*draw_engine_=nullptr;ntgui_widget_frame::Engine*frame_engine_=nullptr;\n bool draw_method(Word,Id);\n static bool draw_invoke(void*,ntgui_widget_draw::Engine&,Word,Id,const Value*,std::size_t);\n static bool draw_callbacks(void*,ntgui_widget_draw::Engine&,Id,Id,Word);\n bool fail(OwnerStatus,Word);')
write('owner.hpp',h)
c=read('owner.cpp').replace('namespace eqoa::ntgui_scene_pump {','namespace eqoa::ntgui_scene_draw {')
c=c.replace('world_={regions_,count};','regions_[count++]={0x502f00,reinterpret_cast<std::uint8_t*>(raster_),4};regions_[count++]={0x502f18,reinterpret_cast<std::uint8_t*>(raster_+1),8};world_={regions_,count};')
c=c.replace('if(entry==0x14fcfc||entry==0x14fd98||entry==0x171828||entry==0x14b628)', 'if((entry==0x14fcfc||entry==0x14fd98)&&count==0)return o.draw_method(entry,object);if(entry==0x171828||entry==0x14b628)')
c=c.replace('ntgui_widget_frame::Engine&,Word entry','ntgui_widget_frame::Engine&engine,Word entry')
c=c.replace('if(o.status_!=OwnerStatus::Ok)return false;\n if((entry', 'if(o.status_!=OwnerStatus::Ok)return false;\n auto*previous=o.frame_engine_;o.frame_engine_=&engine;struct Guard{Owner&o;ntgui_widget_frame::Engine*p;~Guard(){o.frame_engine_=p;}}guard{o,previous};\n if((entry')
c=c.replace('if(count)return o.fail(OwnerStatus::UnsupportedMethod,entry);','if(count==0&&(entry==0x14fcfc||entry==0x14fd98||entry==0x14d5bc||entry==0x14d678))return o.draw_method(entry,object);\n if(count)return o.fail(OwnerStatus::UnsupportedMethod,entry);')
at=c.index('OwnerStatus Owner::process(')
c=c[:at]+'''bool Owner::draw_method(Word entry,Id object){
 if(status_!=OwnerStatus::Ok)return false;if(draw_engine_)return draw_engine_->execute(entry,object);
 const ntgui_widget_draw::Services api{this,draw_invoke,draw_callbacks};const auto status=ntgui_widget_draw::run(draw_,world_,api,entry,object);return status==ntgui_widget_draw::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::DrawFailure,draw_.failed_at);
}
bool Owner::draw_invoke(void*u,ntgui_widget_draw::Engine&engine,Word entry,Id object,const Value*args,std::size_t count){
 auto&o=*static_cast<Owner*>(u);auto*previous=o.draw_engine_;o.draw_engine_=&engine;struct Guard{Owner&o;ntgui_widget_draw::Engine*p;~Guard(){o.draw_engine_=p;}}guard{o,previous};
 if(entry==0x150054&&count==0){if(!o.frame_engine_)return o.fail(OwnerStatus::UnsupportedMethod,entry);return o.frame_engine_->execute(entry,object);}
 if(entry==0x171828||entry==0x14b628||count)return o.fail(OwnerStatus::UnsupportedMethod,entry);(void)args;
 const auto status=o.update_owner_.update(entry,object);return status==ntgui_scene_updates::Status::Ok||o.fail(OwnerStatus::UpdateFailure,o.update_owner_.failed_entry());
}
bool Owner::draw_callbacks(void*u,ntgui_widget_draw::Engine&engine,Id head,Id object,Word payload){
 auto&o=*static_cast<Owner*>(u);auto*previous=o.draw_engine_;o.draw_engine_=&engine;struct Guard{Owner&o;ntgui_widget_draw::Engine*p;~Guard(){o.draw_engine_=p;}}guard{o,previous};
 const auto status=o.event_owner_.callbacks(head,object,&payload,1);return status==ntgui_scene_events::Status::Ok||o.fail(OwnerStatus::EventFailure,o.event_owner_.failed_entry());
}
'''+c[at:]
write('owner.cpp',c)
c=read('fixture.cpp').replace('namespace eqoa::ntgui_scene_pump {','namespace eqoa::ntgui_scene_draw {').replace('0x31504d50','0x31444853').replace('w.owner.failed_entry()!=0x14fcfc','w.owner.failed_entry()!=0x171828')
c=c.replace('Word(w.storage.arena_used)}','Word(w.storage.arena_used),Word(w.owner.draw_state().status),w.owner.draw_state().failed_at}')
c=c.replace('out.span(w.storage.geometry_globals,sizeof w.storage.geometry_globals);','out.span(w.storage.geometry_globals,sizeof w.storage.geometry_globals);out.span(w.owner.draw_globals(),12);')
write('fixture.cpp',c)
for name in('test_fixture.cpp','fixture.hpp'):
 c=read(name).replace('ntgui_scene_pump','ntgui_scene_draw').replace('scene pump:','scene draw:').replace('Shell rendering','packet submission').replace('before inherited Shell rendering','at real GPU submission')
 write(name,c)
report=dict(source_pins=pins,scope=__doc__)
p=HERE/'derivation.json'
if verify:assert json.loads(p.read_text())==report
else:p.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print('SHD1 derivation verified'if verify else 'SHD1 source derived')
