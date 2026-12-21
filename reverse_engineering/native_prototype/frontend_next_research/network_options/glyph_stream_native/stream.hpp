#pragma once
#include "../font_native/font.hpp"
#include "../font_geometry/geometry.hpp"

namespace eqoa::network_glyph_stream {
namespace font=network_font_native;
namespace geo=network_font;
// Complete/Partial/NoProgress are source18c7f8/18c830 return values0/1/-1.
// Faults below are authored boundaries; they are never original success codes.
enum class Fault:uint32_t { None,NotBound,AlreadyBound,InvalidInput,UnsupportedControl,
    InvalidFont,UnsupportedFace,InvalidGeometry,SinkFailure,Reentrant,ResumeMismatch };
enum class Kind:uint32_t { Palette=1,Upload,Material,Geometry };
struct Context {
    geo::Matrix glyph{},projection{};
    geo::Vec position{},color{};
    float extra_advance=0;
    int32_t advance_override=0;
};
struct Event {
    Kind kind=Kind::Palette;
    uint32_t code=0,record=0,slot=0,qwords=0,face=0;
    // Borrowed for this callback only. Palette references immutable PF bytes;
    // a deferred palette reference requires that owner until real completion.
    // Upload points to caller scratch: consume/copy all pixels before return,
    // since the next upload will overwrite it. Geometry is callback-local too.
    const uint8_t* bytes=nullptr;size_t byte_count=0;
    uint16_t cell_width=0,cell_height=0;
    uint64_t tex0=0,tex1=0;
    const geo::Output* geometry=nullptr;
};
struct Sink { void* context=nullptr;bool(*emit)(void*,const Event&)=nullptr; };
struct Scratch { uint8_t* data=nullptr;size_t bytes=0; };
struct Row { uint32_t code=0,uploaded=0;int32_t slot=-1;uint32_t face=0,bitmap=0,metrics=0; };
struct Snapshot {
    Row rows[3]{};uint32_t order[3]{0,1,2};uint16_t layout[8]{};
    uint32_t current_face=0,material_pending=0,used_qwords=0;
    size_t cursor=0;geo::Vec position{};Fault fault=Fault::None;
};
struct Result { int32_t source_result=-1;Fault fault=Fault::None;uint32_t used_qwords=0;size_t cursor=0; };
class Stream {
public:
    Stream()=default;Stream(const Stream&)=delete;Stream& operator=(const Stream&)=delete;
    // One borrowed immutable PF, one three-record cache,128x128 PSMT4 atlas.
    // Rebinding is rejected; this object must outlive any deferred backend
    // references to it, and the caller retains PF/text ownership separately.
    // Caller supplies at least8192 upload bytes (maximum128x128 PSMT4 cell).
    // This storage remains separately owned and writable for the bound life.
    Fault bind(font::Bytes font,const Context&,Scratch);
    // Equivalent caller-supplied renderer transform/color/cursor setters;
    // changing a label's origin does not discard the original cache.
    Fault configure(const Context&);
    // Explicit fresh/resume low-level services. The17f728 wrapper prefix and
    // its automatic resume/result global are outside this component.
    Result draw(font::Bytes owned_text,uint32_t capacity_qwords,const Sink&,bool resume=false);
    Fault snapshot(Snapshot&)const;
private:
    font::Bytes font_{},text_{};Context context_{};Snapshot state_{};Scratch scratch_{};
    bool bound_=false,active_=false;
    uint32_t capacity_=0;Sink sink_{};
    Fault fail(Fault);
    Fault validate_text(font::Bytes)const;
    bool emit(Event&);
    int glyph(uint32_t);
    unsigned choose(uint32_t);
};
}
