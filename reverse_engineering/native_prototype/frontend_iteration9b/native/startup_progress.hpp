#pragma once
#include "ui_geometry.hpp"

namespace eqoa_frontend { namespace startup_progress {
// Direct fields from the VIUIWindow used by SUPPORT 0x8c66a0/0x8c4d90.
// Obtain these from the actual window; height and top padding are not guesses.
struct Window {
    int center_x=0,center_y=0,width=0,height=0,top_padding=18,font_height=21;
    float opacity=0;
};
struct Point { int x=0,y=0; };
struct SolidRectangle {
    // The original triangle fan order, with original endpoints retained even
    // for zero/negative fill widths. No progress or viewport clipping here.
    Point vertices[4];
    float red=0,green=0,blue=0.8f,alpha=1;
    unsigned blend=0;
    bool material_dither=true;
};
enum class Kind { Sprite, SolidRectangle };
struct Command {
    Kind kind=Kind::Sprite;
    ui_geometry::Command sprite{};
    SolidRectangle solid{};
};
struct Output { void (*emit)(const Command&,void*)=nullptr; void* context=nullptr; };
enum class Result { Emitted, MissingSink, InvalidWindow, InvalidProgress, CoordinateOverflow, MissingSprite };

// Emits original StretchBlitEx, expanded BlitFrame, then solid FillRectangle.
// Both command kinds must be implemented by the caller before passing a sink.
// Finite progress is not clamped: MCERR owns its progress calculation. Out-of-
// range float-to-int conversion/coordinate overflow are explicit port boundaries.
// Texture clipping/sampling and solid triangle rasterization belong to the real
// renderer. Fill alpha is always 1; it does not inherit window opacity.
Result draw(const Window&,int relative_x,int row,int width,float progress,Output);
}}
