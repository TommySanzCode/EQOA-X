#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_label_backend {
struct Bytes {const std::uint8_t* data=nullptr;std::size_t size=0;};
struct Output {std::uint8_t* data=nullptr;std::size_t size=0;};
enum class Status:std::uint32_t {Ok,InvalidOwnedInput,UnsupportedName,BufferTooSmall};
struct Result {std::int64_t source_result=-1;std::uint32_t name_bytes=0;};
// The installed initial NTGUI callback100298 literally returns zero.
std::uint32_t context_token() noexcept;
// Pass the actual immutable current PF collection. No selected glyph, scale,
// font substitute or reconstructed metadata is used. A null/empty collection
// is original missing-collection result-1 with untouched output, not an error.
// Installed=false models152ae8's absent callback with the same no-write result.
Status context_info(Bytes collection,Output output,Result& result,bool installed=true) noexcept;
}
