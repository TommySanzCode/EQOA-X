#include "presentation.hpp"
#include <hal/video.h>
#include <pbkit/pbkit.h>
#include <windows.h>
#include <cstdint>
#include <cstring>

namespace eqoa_runtime_xbox {
namespace {
constexpr unsigned width=640, height=480, logical_height=448, viewport_y=16;
constexpr std::uint32_t physical_mask=0x03ffffffu;
PresentationStatus status;
std::uint32_t scanout() { return VIDEOREG(PCRTC_START) & physical_mask; }
std::uint32_t address(const void* p) {
    return static_cast<std::uint32_t>(reinterpret_cast<std::uintptr_t>(p)) & physical_mask;
}
bool timed_out(DWORD start, std::uint32_t limit) {
    return static_cast<std::uint32_t>(GetTickCount()-start) >= limit;
}
PresentationResult fault(PresentationResult reason) {
    status.faulted=true;
    return reason;
}
}

PresentationResult presentation_open() {
    if (status.open) return PresentationResult::AlreadyOpen;
    if (!XVideoSetMode(width,height,32,REFRESH_DEFAULT)) return PresentationResult::ModeFailed;
    pb_set_color_format(NV097_SET_SURFACE_FORMAT_COLOR_LE_A8R8G8B8,false);
    if (pb_init()!=0) return PresentationResult::PbkitFailed;
    // At640x32bpp, the installed pbkit's logical and tile pitches both equal2560.
    // Reject other geometries rather than silently treating a tiled pitch as640.
    if (pb_back_buffer_width()!=width || pb_back_buffer_height()!=height ||
        pb_back_buffer_pitch()!=width*4u) {
        pb_kill();
        return PresentationResult::GeometryMismatch;
    }
    status=PresentationStatus{};
    status.open=true;
    status.last_scanout_address=scanout();
    return PresentationResult::Ok;
}

PresentationResult presentation_submit(const std::uint32_t* pixels, unsigned stride,
                                       std::uint32_t timeout_ms) {
    if (!status.open) return PresentationResult::NotOpen;
    if (status.faulted) return PresentationResult::Faulted;
    if (!pixels || stride<width || stride>0x3fffffffu/logical_height || !timeout_ms)
        return PresentationResult::InvalidArgument;
    const DWORD started=GetTickCount();
    while (pb_busy()) {
        if(timed_out(started,timeout_ms)) return fault(PresentationResult::Timeout);
        Sleep(1);
    }
    pb_reset();
    auto* back=reinterpret_cast<std::uint32_t*>(pb_back_buffer());
    // No outstanding submitted frame exists here: previous submit waits for
    // both actual scanout-address change and GPU-idle. Never CPU-write scanout.
    if (!back || address(back)==scanout()) return fault(PresentationResult::UnsafeBackBuffer);
    const DWORD copy_started=GetTickCount();
    for(unsigned y=0;y<viewport_y;++y)
        for(unsigned x=0;x<width;++x) back[y*width+x]=0xff000000u;
    for(unsigned y=0;y<logical_height;++y)
        std::memcpy(back+(y+viewport_y)*width,pixels+y*stride,width*sizeof(*pixels));
    for(unsigned y=viewport_y+logical_height;y<height;++y)
        for(unsigned x=0;x<width;++x) back[y*width+x]=0xff000000u;
    XVideoFlushFB();
    const DWORD copy_ms=GetTickCount()-copy_started;
    while(pb_finished()) {
        if(timed_out(started,timeout_ms)) return fault(PresentationResult::Timeout);
        Sleep(1);
    }
    // pbkit's vblank ISR performs the register swap. A plain vblank wait is not
    // proof of completion: PB_FINISHED may have become ready after that blank.
    const std::uint32_t submitted=address(back);
    while(scanout()!=submitted || pb_busy()) {
        if(timed_out(started,timeout_ms)) return fault(PresentationResult::Timeout);
        Sleep(1);
    }
    status.last_scanout_address=submitted;
    status.last_copy_ms=copy_ms;
    status.last_total_ms=GetTickCount()-started;
    status.last_wait_ms=status.last_total_ms-copy_ms;
    ++status.completed_frames;
    return PresentationResult::Ok;
}

PresentationStatus presentation_status() { return status; }
void presentation_close() {
    if(!status.open) return;
    pb_kill();
    status=PresentationStatus{};
}
const char* presentation_result_name(PresentationResult result) {
    switch(result) {
    case PresentationResult::Ok:return "ok";
    case PresentationResult::AlreadyOpen:return "already open";
    case PresentationResult::NotOpen:return "not open";
    case PresentationResult::InvalidArgument:return "invalid argument";
    case PresentationResult::ModeFailed:return "video mode failed";
    case PresentationResult::PbkitFailed:return "pbkit initialization failed";
    case PresentationResult::GeometryMismatch:return "unexpected framebuffer geometry";
    case PresentationResult::UnsafeBackBuffer:return "back buffer aliases scanout";
    case PresentationResult::Timeout:return "presentation completion timeout";
    case PresentationResult::Faulted:return "presentation faulted";
    }
    return "unknown presentation result";
}
}
