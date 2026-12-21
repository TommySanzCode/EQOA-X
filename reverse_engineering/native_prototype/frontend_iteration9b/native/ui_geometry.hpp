#ifndef EQOA_FRONTEND_UI_GEOMETRY_HPP
#define EQOA_FRONTEND_UI_GEOMETRY_HPP
#include <cstdint>
namespace eqoa_frontend { namespace ui_geometry {
struct Command {
    std::uint32_t id;
    int x,y,source_width,source_height,target_width,target_height;
    std::uint32_t flags,blend;
    float alpha;
    bool scaled;
};
typedef void (*Sink)(const Command&,void*);
struct Output { Sink sink; void* context; };
struct FramePiece { std::uint32_t id,flags; };
struct TextAnchor { int x,y; };
// Source geometry for the recovered UI table. A required sink and positive
// sprite dimensions are authored boundary checks. Coordinates/dimensions must
// stay in signed-int range under addition; renderer clipping is downstream.
bool sprite(Output,std::uint32_t id,int x,int y,float alpha,std::uint32_t blend,
            std::uint32_t flags=0,int width=-1,int height=-1);
bool stretch(Output,std::uint32_t id,int x,int y,int width,int height,float alpha,std::uint32_t blend);
bool horizontal(Output,std::uint32_t id,int x,int y,int length,float alpha,std::uint32_t blend,std::uint32_t flags=0);
bool vertical(Output,std::uint32_t id,int x,int y,int length,float alpha,std::uint32_t blend,std::uint32_t flags=0);
bool rect(Output,std::uint32_t id,int x,int y,int width,int height,float alpha,std::uint32_t blend);
// Piece order: TL, top, TR, right, BR, bottom, BL, left.
bool frame(Output,int x,int y,int width,int height,const FramePiece (&pieces)[8],float alpha,std::uint32_t blend,bool include_left=true);
bool fill_frame(Output,int x,int y,int width,int height,const FramePiece (&pieces)[8],std::uint32_t fill_id,float alpha,std::uint32_t blend,bool include_left=true);
// Source two-texture bar: the same cap is mirrored at the right edge.
bool bar(Output,int x,int y,int width,std::uint32_t cap_id,std::uint32_t middle_id,float alpha,std::uint32_t blend,int text_alignment,TextAnchor* anchor);
// Source three-texture bar: distinct left/right caps, neither mirrored.
bool bar_three(Output,int x,int y,int width,std::uint32_t left_id,std::uint32_t right_id,std::uint32_t middle_id,float alpha,std::uint32_t blend,int text_alignment,TextAnchor* anchor);
} }
#endif
