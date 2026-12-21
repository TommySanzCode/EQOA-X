#pragma once
#include "events.hpp"
#include "../callback_lists_native/callbacks.hpp"
namespace eqoa::ntgui_root_events {
// Adapter for the concrete151524 owner. Caller may use it from a larger pump
// service owner, preserving a shared callback budget across the entire pass.
bool invoke_callbacks(ntgui_callbacks::Storage&,const ntgui_callbacks::Services&,
 Id head,Id widget,Id payload=0) noexcept;
}
