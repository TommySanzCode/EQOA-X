#pragma once
#include "../native/runtime.hpp"

namespace eqoa_runtime_xbox {
// Explicit fields avoid treating struct padding as a state change. Reports
// are passive snapshots; no query/open is made by this comparison or cleanup.
inline bool network_changed(const eqoa_frontend::RuntimeNetworkReport&a,const eqoa_frontend::RuntimeNetworkReport&b){
    return a.attached!=b.attached||a.queried!=b.queried||a.completed!=b.completed||a.absent!=b.absent||
        a.handle_owned!=b.handle_owned||a.queries!=b.queries||a.error!=b.error||a.close_error!=b.close_error||
        a.bytes!=b.bytes||a.read_boundary!=b.read_boundary||a.count_boundary!=b.count_boundary||
        a.type0_count!=b.type0_count||a.original_result!=b.original_result||
        a.notice_configured!=b.notice_configured||a.notice_visible!=b.notice_visible||
        a.notice_focused!=b.notice_focused||a.notice_boundary!=b.notice_boundary||
        a.notice_rows!=b.notice_rows||a.notice_selection!=b.notice_selection||
        a.window_margin!=b.window_margin||a.window_height!=b.window_height;
}
// The caller's local Reader outlives this function. A failed close retains its
// actual native handle; never return into Reader destruction until detach has
// succeeded. Wait/log callbacks are launcher policy, not network services.
template<class Wait,class Log>
void network_detach_before_release(Wait wait,Log log){
    auto previous=eqoa_frontend::runtime_network_report();
    for(;;){
        const bool detached=eqoa_frontend::runtime_detach_network();
        const auto current=eqoa_frontend::runtime_network_report();
        if(network_changed(current,previous))log(current);
        previous=current;
        if(detached)return;
        wait();
    }
}
}
