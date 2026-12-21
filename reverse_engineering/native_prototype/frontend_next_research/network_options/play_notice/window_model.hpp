#pragma once
// Bounded geometry reference for a real VIUIWindow sink. Init preserves title
// and opacity. set_title receives a valid non-null UTF16 string; nonempty only
// controls whether its copied title buffer causes Draw to emit a title bar.
namespace eqoa { namespace play_notice {
struct WindowModel {int x=0,y=0,width=0,rows=0,font_height=21,margin=18,height=36;bool title_nonempty=false;};
inline bool window_init(WindowModel&w,int x,int y,int width,int rows,int font_height){
    if(x<-4096||x>4096||y<-4096||y>4096||width<0||width>4096||rows<0||rows>256||font_height<4||font_height>64)return false;
    w.x=x;w.y=y;w.width=width;w.rows=rows;w.font_height=font_height;w.margin=18;w.height=rows*(font_height-4)+36;return true;
}
inline void window_set_title(WindowModel&w,bool nonempty){w.height-=2*w.margin;w.margin=24;w.height+=2*w.margin;w.title_nonempty=nonempty;}
inline int half_floor(int x){return x>=0?x/2:-((-x+1)/2);}
inline int window_top(const WindowModel&w){return w.y-half_floor(w.height);}
inline int window_left(const WindowModel&w){return w.x-half_floor(w.width);}
inline int row_center(const WindowModel&w,int row){return window_top(w)+w.margin+(w.font_height-4)*row+5;}
} }
