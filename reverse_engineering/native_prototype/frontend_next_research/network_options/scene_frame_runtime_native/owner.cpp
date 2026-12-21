#include "owner.hpp"
namespace eqoa::ntgui_scene_frame {
Status Owner::bind(retained::Runtime&r,retained::Storage&s,Word screen,Word field) noexcept {
 if(runtime_)return Status::AlreadyBound;
 if(r.storage()!=&s||r.failure().fault!=retained::Fault::Ok||!r.find(screen).id||field>1||s.arena_bytes>16*1048576)return Status::InvalidBinding;
 runtime_=&r;storage_=&s;screen_=screen;field_=field;std::size_t count=0;
 for(std::size_t offset=0;offset<s.arena_bytes;offset+=1048576){const auto left=s.arena_bytes-offset;regions_[count++]={Word(0x4000000+offset),s.arena+offset,left>1048576?1048576:left};}
 const Word classes[]={0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0,0x1c2a20,0x1c59f0};
 for(unsigned i=0;i<9;++i)regions_[count++]={classes[i],reinterpret_cast<std::uint8_t*>(s.factory.classes+i),sizeof(ntgui_bitmap_factory::ClassImage)};
 regions_[count++]={0x502ed4,reinterpret_cast<std::uint8_t*>(s.geometry_globals),sizeof s.geometry_globals};
 regions_[count++]={0x502f28,reinterpret_cast<std::uint8_t*>(&field_),4};regions_[count++]={0x10c7508,reinterpret_cast<std::uint8_t*>(&screen_),4};world_={regions_,count};return status_;
}
bool Owner::geometry_cb(void*u,Word method,Word object,const Word*args,std::size_t count){auto&o=*static_cast<Owner*>(u);return o.runtime_->execute(method,object,args,count)==retained::Fault::Ok;}
bool Owner::frame_cb(void*u,ntgui_widget_frame::Engine&,Word entry,Word object,const Value*args,std::size_t count){
 auto&o=*static_cast<Owner*>(u);
 if(entry==0x152360&&count==0){ntgui_live_geometry::Result result;const ntgui_live_geometry::Services api{&o,nullptr,nullptr,geometry_cb};const auto s=ntgui_live_geometry::run(o.geometry_,o.world_,api,entry,object,0,0,result);if(s!=ntgui_live_geometry::Status::Ok){o.status_=Status::GeometryFailure;return false;}return true;}
 if(count>2){o.status_=Status::RuntimeFailure;return false;}
 Word values[2]{};for(std::size_t i=0;i<count;++i){if(args[i]>0xffffffffu){o.status_=Status::RuntimeFailure;return false;}values[i]=Word(args[i]);}
 const auto result=o.runtime_->execute(entry,object,values,count);if(result!=retained::Fault::Ok){o.status_=Status::RuntimeFailure;return false;}return true;
}
Status Owner::activate(Value value) noexcept {
 if(!runtime_)return Status::InvalidBinding;if(status_!=Status::Ok)return status_;
 const ntgui_widget_frame::Services api{this,frame_cb};const auto s=ntgui_widget_frame::run(frame_,world_,api,0x137320,0,value);if(s!=ntgui_widget_frame::Status::Ok&&status_==Status::Ok)status_=Status::FrameFailure;return status_;
}
Status Owner::process(Word object) noexcept {
 if(!runtime_)return Status::InvalidBinding;if(status_!=Status::Ok)return status_;
 const ntgui_widget_frame::Services api{this,frame_cb};const auto s=ntgui_widget_frame::run(frame_,world_,api,0x14c778,object);if(s!=ntgui_widget_frame::Status::Ok&&status_==Status::Ok)status_=Status::FrameFailure;return status_;
}
}
