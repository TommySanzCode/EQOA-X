#pragma once
#include <cstdint>

namespace eqoa_frontend { namespace copy_prohibition {
// A branch contract for SUPPORT 0x803738, not a native protection service.
// Entry attributes are a concrete memory snapshot, even when GetDir reported
// failure: the source reads that memory before checking completion_result.
struct Input {
    std::int64_t getdir_submission=0,getdir_sync=1;
    std::int32_t completion_result=1;
    std::uint16_t entry_attributes=0;
    std::int64_t setinfo_submission=0,setinfo_sync=1;
    std::int32_t setinfo_completion=0;
};
struct Outcome {
    std::int32_t original_return=-1;
    bool read_attributes=false,setinfo_submitted=false,setinfo_waited=false;
    bool allocation_released=true;
    std::uint16_t attributes_after=0;
};
inline Outcome evaluate(const Input& i){
    Outcome o{};o.attributes_after=i.entry_attributes;
    if(i.getdir_submission!=0||i.getdir_sync!=1)return o;
    o.read_attributes=true;o.original_return=0;
    if(i.entry_attributes&8){o.allocation_released=false;return o;}
    if(i.completion_result==1){
        o.attributes_after=static_cast<std::uint16_t>(i.entry_attributes|8);
        o.setinfo_submitted=true;
        o.setinfo_waited=i.setinfo_submission==0;
    }
    // SetFileInfo submission/completion failures never change source return.
    return o;
}
// Native status must remain distinct from the original function's return.
enum class NativeProtection {
    Unsupported, LogicalFlagPersisted, MetadataWriteFailed,
    MetadataReadbackFailed, MetadataInvalid, PortCopyDenied
};
// LogicalFlagPersisted does not imply FATX/dashboard/external-copy enforcement.
// No default callback returns success and no partition attributes are changed.
}}
