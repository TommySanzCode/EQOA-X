#include "callback_bridge.hpp"
namespace eqoa::ntgui_root_events {
bool invoke_callbacks(ntgui_callbacks::Storage& storage,const ntgui_callbacks::Services& services,Id head,Id widget,Id payload) noexcept {
 return ntgui_callbacks::invoke(storage,services,head,widget,payload)==ntgui_callbacks::Status::Ok;
}
}
