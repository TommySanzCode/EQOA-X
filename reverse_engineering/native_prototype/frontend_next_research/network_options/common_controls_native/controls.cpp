#include "controls.hpp"
#include <cstddef>
namespace eqoa::ntgui_common_controls {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
Status fail(State&s,Status status,Word entry){if(s.status==Status::Ok){s.status=status;s.failed_entry=entry;}return s.status;}
bool start(State&s,const Services&api,Word(&g)[4],Word entry){
 if(s.status!=Status::Ok)return false;if(s.busy){fail(s,Status::Reentrant,entry);return false;}
 if(!api.properties||!api.opacity||overlap(&s,sizeof s,&api,sizeof api)||overlap(&s,sizeof s,g,sizeof g)||overlap(&api,sizeof api,g,sizeof g)){fail(s,Status::InvalidInput,entry);return false;}
 s.busy=true;return true;
}
bool accepted(State&s,bool okay,Word entry){if(!okay)fail(s,Status::ServiceFailure,entry);if(s.status!=Status::Ok)return false;++s.completed_calls;return true;}
bool apply(State&s,const Services&api,Word(&g)[4],Word target,Value enabled,Value opacity){
 if(!accepted(s,api.properties(api.user,target,enabled),0x14c93c))return false;
 const auto alpha=enabled?Value(0xff):opacity;
 if(!accepted(s,api.opacity(api.user,target,alpha),0x14d070))return false;
 if(target==g[0]&&!accepted(s,api.opacity(api.user,g[1],alpha),0x14d070))return false;
 if(target==g[2]&&!accepted(s,api.opacity(api.user,g[3],alpha),0x14d070))return false;
 return true;
}
}
Status set(State&s,const Services&api,Word(&g)[4],Word target,Value enabled,Value opacity) noexcept {
 if(!start(s,api,g,0x10a218))return s.status;apply(s,api,g,target,enabled,opacity);s.busy=false;return s.status;
}
Status hide(State&s,const Services&api,Word(&g)[4]) noexcept {
 if(!start(s,api,g,0x137358))return s.status;
 const auto first=g[0];if(first&&!apply(s,api,g,first,0,0)){s.busy=false;return s.status;}
 const auto second=g[2];if(second)apply(s,api,g,second,0,0);s.busy=false;return s.status;
}
}
