#pragma once
#include <cstddef>
#include <cstdint>

namespace eqoa::network_font_native {
// Missing/End/Malformed are original observable outcomes. The remaining
// failures are explicit bounds/ownership boundaries added by this adapter.
enum class Status : uint32_t { Ok, Missing, End, Malformed, AtStart,
    InvalidOwnedInput, InvalidFont, UnsupportedFormat, BufferTooSmall, InvalidGlyph };
struct Bytes { const uint8_t* data=nullptr;size_t size=0; };
struct Glyph {
    const uint8_t* owner=nullptr;
    int32_t code=0;
    uint32_t face=0,index=0,bitmap=0,metrics_offset=0,palette=0,stride=0;
    int16_t width=0,height=0,metrics[8]{};
    uint16_t bpp=0;
};
struct Cell { uint32_t width=0,height=0;size_t bytes=0; };
class Collection {
public:
    explicit Collection(Bytes bytes):bytes_(bytes){}
    Status lookup(int32_t code,Glyph& result) const;
    Status cell_layout(const Glyph& glyph,Cell& result) const;
    Status upload_cell(const Glyph& glyph,uint8_t* output,size_t capacity,Cell& result) const;
    Status palette_rgba(const Glyph& glyph,uint8_t* output,size_t capacity) const;
private:
    Bytes bytes_;
    bool span(uint64_t offset,uint64_t count) const;
    uint16_t u16(uint64_t offset) const;
    uint32_t u32(uint64_t offset) const;
    Status validate(const Glyph& glyph) const;
};
struct CursorResult { int32_t code=0;size_t cursor=0; };
// The caller retains immutable storage. No copied string or normalized UTF-8.
Status next_utf8(Bytes text,size_t cursor,CursorResult& result);
Status rewind_utf8(Bytes text,size_t cursor,CursorResult& result);
}
