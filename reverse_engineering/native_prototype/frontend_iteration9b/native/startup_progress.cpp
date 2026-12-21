#include "startup_progress.hpp"
#include "../assets/assets.hpp"
#include <cmath>
#include <cstdint>
#include <initializer_list>
#include <limits>

namespace eqoa_frontend { namespace startup_progress {
namespace {
bool fits(std::int64_t v){return v>=std::numeric_limits<int>::min()&&v<=std::numeric_limits<int>::max();}
void emit_sprite(const ui_geometry::Command& sprite,void* context){
    const auto& out=*static_cast<Output*>(context);Command command;command.sprite=sprite;
    out.emit(command,out.context);
}
}
Result draw(const Window& w,int relative_x,int row,int width,float progress,Output out){
    if(!out.emit)return Result::MissingSink;
    if(w.width<=0||w.height<=0||w.font_height<=4||width<=0||
       !std::isfinite(w.opacity)||w.opacity<0||w.opacity>1)return Result::InvalidWindow;
    if(!std::isfinite(progress))return Result::InvalidProgress;
    volatile float source_width=static_cast<float>(width);
    volatile float filled=source_width*progress;
    if(!std::isfinite(filled)||double(filled)<-2147483648.0||double(filled)>=2147483648.0)
        return Result::InvalidProgress;
    const auto extent=static_cast<int>(filled); // R5900 cvt.w.s (truncation in pinned SLEIGH).
    const std::int64_t left=std::int64_t(w.center_x)-(w.width>>1)+relative_x;
    const std::int64_t center=std::int64_t(w.center_y)-(w.height>>1)+w.top_padding+
        std::int64_t(w.font_height-4)*row+5;
    const std::int64_t frame_left=left-4,frame_top=center-7,frame_width=std::int64_t(width)+8;
    const std::int64_t frame_height=std::int64_t(w.font_height)-4;
    const std::int64_t fill_right=left+extent,fill_top=center-4,fill_bottom=fill_top+w.font_height-8;
    for(auto value:{left,center,frame_left,frame_top,frame_width,frame_height,
                   frame_left+frame_width,frame_top+frame_height,fill_right,fill_top,fill_bottom})
        if(!fits(value))return Result::CoordinateOverflow;
    // Preflight all resources to avoid a partially drawn missing-resource bar.
    for(unsigned id:{0x3du,0x65u,0x66u,0x67u,0x68u,0x69u,0x6au}){
        const auto* sprite=assets::ui_sprite(id);
        if(!sprite||sprite->id!=id||sprite->width<=0||sprite->height<=0)return Result::MissingSprite;
        if(id==0x65||id==0x67||id==0x69||id==0x6a)
            for(auto value:{frame_left+sprite->width,frame_left+frame_width-sprite->width,
                           frame_top+sprite->height,frame_top+frame_height-sprite->height})
                if(!fits(value))return Result::CoordinateOverflow;
    }
    ui_geometry::Output geometry{emit_sprite,&out};
    volatile float background_alpha=w.opacity*0.1f;
    ui_geometry::stretch(geometry,0x3d,int(frame_left),int(frame_top),int(frame_width),int(frame_height),background_alpha,3);
    const ui_geometry::FramePiece frame[8]={{0x65,0},{0x66,0},{0x67,0},{0x68,0},{0x6a,0},{0x66,0},{0x69,0},{0x68,0}};
    ui_geometry::frame(geometry,int(frame_left),int(frame_top),int(frame_width),int(frame_height),frame,w.opacity,0,true);
    Command command;command.kind=Kind::SolidRectangle;
    command.solid.vertices[0]={int(left),int(fill_top)};
    command.solid.vertices[1]={int(fill_right),int(fill_top)};
    command.solid.vertices[2]={int(fill_right),int(fill_bottom)};
    command.solid.vertices[3]={int(left),int(fill_bottom)};
    out.emit(command,out.context);
    return Result::Emitted;
}
}}
