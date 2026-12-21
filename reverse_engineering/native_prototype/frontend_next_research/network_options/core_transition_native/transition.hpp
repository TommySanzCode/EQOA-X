#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_core_transition {
using Word=std::uint32_t;
struct Object {Word id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
enum class Status:Word {Ok,InvalidOwnedInput,UnknownEntry,UnsupportedDescriptor};
// Actual14d89c opacity preparation,14d900/14d930 activity start/reset,
//14d95c activity preparation. Each call advances only its original descriptor.
// Unequal descriptors admit the source-backed bounded domain: goal1..1000000,
// divisor1..1024,current0..goal. Equal endpoints and inactive paths do not
// reject unused descriptor fields. Interpolation preserves full64 fraction
// and signed32 endpoint wrap. No timer, clock, draw scheduling or allocation.
// Unknown/out-of-domain calls preserve the entire borrowed image. Native
// statuses are integration boundaries, not original PS2 error results.
Status run(Word entry,Object) noexcept;
}
