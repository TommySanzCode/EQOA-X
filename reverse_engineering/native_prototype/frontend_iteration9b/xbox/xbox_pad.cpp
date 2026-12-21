#include "xbox_pad.hpp"
#include <windows.h>
#include <usbh_lib.h>
#include <xid_driver.h>

namespace eqoa_runtime_xbox {
namespace {
xid_dev_t* volatile selected = nullptr;
volatile std::uint32_t selected_uid = 0;
// A single atomic word publishes both validity and the complete held state.
// Valid + no buttons is distinguishable from a not-yet-received report.
volatile LONG published = 0;
constexpr LONG kValid = 0x10000;
bool initialized = false;

// Installed usbh_xbox.c invokes OHCI completion callbacks from its queued DPC;
// hub disconnect callbacks run during polling. Original Xbox is one processor.
// Raise the short shared-state critical regions to DPC level so validation and
// publication cannot be separated by a disconnect/selection state change.
struct StateGuard {
    KIRQL previous;
    StateGuard():previous(KeRaiseIrqlToDpcLevel()) {}
    ~StateGuard() { KfLowerIrql(previous); }
};

void invalidate() { InterlockedExchange(&published, 0); }
void received(UTR_T* transfer) {
    if (!transfer) return;
    StateGuard guard;
    xid_dev_t* const device = static_cast<xid_dev_t*>(transfer->context);
    if (!device || device != selected || device->uid != selected_uid) return;
    // The driver clears hw_pipe before deferred endpoint removal. Never restart
    // an aborted/cancelled endpoint while its disconnect callback is pending.
    if (transfer->status < 0 || !transfer->ep || !transfer->ep->hw_pipe) {
        invalidate();
        return;
    }
    std::uint32_t held = 0;
    if (!decode_xid_buttons(transfer->buff, transfer->xfer_len, transfer->status >= 0, held)) {
        invalidate();
    } else {
        InterlockedExchange(&published, kValid | static_cast<LONG>(held));
    }
    // libusbohci's HID callback resubmits the same completed interrupt UTR.
    // Keep XID's ownership in utr_list; no allocation/free in this callback.
    // Reset the XID completion flag before resubmission so the next main poll
    // cannot reclaim a live UTR as though the previous transfer were done.
    transfer->xfer_len = 0;
    transfer->bIsTransferDone = 0;
    if (usbh_int_xfer(transfer) != USBH_OK) {
        transfer->bIsTransferDone = 1;
        invalidate();
    }
}
void disconnected(xid_dev_t* device, int) {
    // The existing driver cancels/frees its UTRs before this callback and only
    // then recycles the device object. It never writes the recovered edge cache.
    {
        StateGuard guard;
        if (device != selected || device->uid != selected_uid) return;
        invalidate();
        selected = nullptr;
        selected_uid = 0;
    }
    DbgPrint("FRT1 controller disconnected; original edge cache retained\n");
}
}

void pad_initialize() {
    if (initialized) return;
    usbh_core_init();
    usbh_xid_init();
    usbh_install_xid_conn_callback(nullptr, disconnected);
    initialized = true;
}
void pad_poll() {
    if (!initialized) return;
    usbh_pooling_hubs();
    if (!selected) {
        for (xid_dev_t* device = usbh_xid_get_device_list(); device; device = device->next) {
            if (device->xid_desc.bType != XID_TYPE_GAMECONTROLLER) continue;
            {
                StateGuard guard;
                invalidate();
                selected_uid = device->uid;
                selected = device;
            }
            DbgPrint("FRT1 controller selected: uid=%lu; awaiting real input report\n",
                     static_cast<unsigned long>(device->uid));
            break;
        }
    }
    StateGuard guard;
    xid_dev_t* const device = selected;
    if (!device) return;
    const int result = usbh_xid_read(device, 0, reinterpret_cast<void*>(received));
    if (result != USBH_OK && result != HID_RET_XFER_IS_RUNNING) invalidate();
}
bool pad_read(eqoa_frontend::OriginalPadSample& output) {
    const LONG snapshot = InterlockedCompareExchange(&published, 0, 0);
    return map_pad_sample(static_cast<std::uint32_t>(snapshot) & 0xffu,
                          (snapshot & kValid) != 0, output);
}
bool pad_connected() { return selected != nullptr; }
void pad_shutdown() {
    if (!initialized) return;
    {
        StateGuard guard;
        selected = nullptr;
        selected_uid = 0;
        invalidate();
    }
    usbh_install_xid_conn_callback(nullptr, nullptr);
    usbh_core_deinit();
    initialized = false;
}
}
