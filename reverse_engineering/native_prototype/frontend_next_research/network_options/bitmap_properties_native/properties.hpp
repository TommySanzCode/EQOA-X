#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_bitmap_properties {
enum class Status:uint32_t { Ok, InvalidOwnedInput, UnknownClass, UnsupportedCallback };
struct Object { uint8_t* data=nullptr;size_t bytes=0; };
// bits retains the original low64 scalar/resource-handle value. Indirect setters
// copy from the separately owned pointee; it must not alias the object image.
struct Property { uint32_t key=0;uint64_t bits=0;const uint8_t* indirect=nullptr;size_t indirect_bytes=0; };
uint32_t object_bytes(uint32_t class_id) noexcept;
// Only property defaults/requests; no allocation, class init hooks, parent links,
// notifications or render hooks. chain=true traverses ancestors first. Factory
// creation must interleave each class's own defaults/requests with its real hooks.
// Rejections preserve the complete object. Nonzero callback-list values require
// an allocating owner and are an explicit UnsupportedCallback boundary here.
Status defaults(Object,uint32_t class_id,bool chain=true) noexcept;
Status apply(Object,uint32_t class_id,const Property*,size_t count,bool chain=true) noexcept;
}
