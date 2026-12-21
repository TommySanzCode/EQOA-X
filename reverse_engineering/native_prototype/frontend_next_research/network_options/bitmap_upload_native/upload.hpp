#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_bitmap_upload {
using Word=std::uint32_t;using Id=Word;
struct Object{Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
enum class Status:Word{Ok,InvalidOwnership,UnknownEntry,UnsupportedBank,Reentrant};
struct State{Status status=Status::Ok;Word failed_at=0,writes=0;bool busy=false;};
// Original15e030 image and15e110 palette DMA/VIF REF header construction.
// Preserves logical source addresses/count wrapping. Does not dereference or
// upload those addresses, allocate textures, queue packets or rasterize pixels.
Status run(State&,Word entry,Object) noexcept;
}
