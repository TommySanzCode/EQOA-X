#include "text.hpp"
#include <cstring>

namespace eqoa::ntgui_text {
namespace {
using FS=network_font_native::Status;
bool finite(float f){uint32_t word;std::memcpy(&word,&f,4);return (word&0x7f800000)!=0x7f800000;}
bool owned(Bytes b){return b.data&&b.size&&b.size<=0x7fffffff&&uintptr_t(b.data)<=UINTPTR_MAX-b.size;}
bool overlaps(const void* p,size_t n,Bytes b){
    const auto a=uintptr_t(p),z=uintptr_t(b.data);
    return a>UINTPTR_MAX-n||(a<z+b.size&&z<a+n);
}
int16_t h16(Bytes b,size_t at){uint16_t u=uint16_t(b.data[at])|uint16_t(b.data[at+1])<<8;int16_t v;std::memcpy(&v,&u,2);return v;}
float f32(Bytes b,size_t at){float f;std::memcpy(&f,b.data+at,4);return f;}
Status check(Bytes font,Bytes text,float scale,int32_t spacing){
    if(!owned(font)||!owned(text)||text.size>4096)return Status::InvalidOwnedInput;
    if(font.size<0x60)return Status::InvalidFont;
    if(!finite(scale)||scale<0||scale>4||spacing< -65536||spacing>65536)return Status::UnsupportedTransform;
    return Status::Ok;
}
Status next(Bytes text,size_t& cursor,int32_t& code){
    network_font_native::CursorResult r;
    const auto status=network_font_native::next_utf8(text,cursor,r);
    if(status==FS::End){code=0;return Status::Ok;}
    if(status!=FS::Ok)return Status::UnsupportedText;
    cursor=r.cursor;code=r.code;
    if(code&&code<32)return Status::UnsupportedText;
    return Status::Ok;
}
Status calculate(Bytes font,Bytes text,float scale,int32_t spacing,Measure& output){
    network_font_native::Collection collection(font);
    const float extra=float(spacing/16)*scale;
    float x=0,maximum=0;size_t at=0;
    for(;;){
        int32_t code=0;auto s=next(text,at,code);if(s!=Status::Ok)return s;if(!code)break;
        if(code==0xfeff||code==0xfffe||code==0xffff)continue;
        network_font_native::Glyph g;auto gs=collection.lookup(code,g);
        if(gs==FS::Missing)gs=collection.lookup(0xd818,g);
        if(gs==FS::Missing)continue;
        if(gs!=FS::Ok)return Status::InvalidFont;
        if(uint64_t(g.face)+0x1c>font.size)return Status::InvalidFont;
        const float mx=f32(font,g.face+0x14),my=f32(font,g.face+0x18);
        if(!finite(mx)||!finite(my)||mx<=0||mx>4||my<=0||my>4)return Status::UnsupportedTransform;
        if(g.metrics[4]<0||g.metrics[5]>0||g.metrics[6]<0)return Status::UnsupportedGeometry;
        const float sx=scale*mx,tx=extra*mx,half=float(g.metrics[6])*0.5f;
        const float left=(tx+sx*-half)-tx,right=(tx+sx*half)-tx;
        const float low=left<0?left:0,high=right>0?right:0;
        x=(x-low)+(high+extra);if(x>maximum)maximum=x;
    }
    if(!finite(maximum)||maximum>67108864)return Status::UnsupportedGeometry;
    const float width=float(int32_t(maximum))+extra;
    const float height=float(int32_t(h16(font,0x50))-h16(font,0x52))*scale;
    if(!finite(width)||width< -67108864||width>67108864||!finite(height)||height< -67108864||height>67108864)return Status::UnsupportedGeometry;
    output.width=int32_t(width)*16;output.height=int32_t(height)*16;return Status::Ok;
}
bool bounded(int32_t v){return v>=-1048576&&v<=1048576;}
}
Status measure(Bytes font,Bytes text,float scale,int32_t spacing,Measure& output){
    auto s=check(font,text,scale,spacing);if(s!=Status::Ok)return s;
    if(overlaps(&output,sizeof output,font)||overlaps(&output,sizeof output,text))return Status::InvalidOwnedInput;
    Measure result;s=calculate(font,text,scale,spacing,result);if(s==Status::Ok)output=result;return s;
}
Status layout(Bytes font,Bytes text,Bytes ellipsis,const Layout& p,Result& output){
    auto s=check(font,text,p.scale,p.spacing);if(s!=Status::Ok)return s;
    if(!owned(ellipsis)||ellipsis.size>4096||overlaps(&output,sizeof output,font)||overlaps(&output,sizeof output,text)||overlaps(&output,sizeof output,ellipsis)||overlaps(&output,sizeof output,{reinterpret_cast<const uint8_t*>(&p),sizeof p}))return Status::InvalidOwnedInput;
    if(!bounded(p.x)||!bounded(p.y)||!bounded(p.width)||!bounded(p.height)||!bounded(p.bias)||!bounded(p.border)||!bounded(p.left)||!bounded(p.right)||!bounded(p.top)||!bounded(p.bottom)||!bounded(p.pad_x)||!bounded(p.pad_y)||!bounded(p.previous_x)||!bounded(p.previous_y))return Status::InvalidLayout;
    Measure full,ending;s=calculate(font,text,p.scale,p.spacing,full);if(s!=Status::Ok)return s;
    s=calculate(font,ellipsis,p.scale,p.spacing,ending);if(s!=Status::Ok)return s;
    Result r;r.width=full.width;r.height=full.height;r.x=p.previous_x;r.y=p.previous_y;r.ellipsis_width=ending.width;
    const int32_t available=p.width-2*p.border-2*p.pad_x-p.left-p.right;
    if(p.mode==1&&p.truncate&&available<r.width){
        r.truncated=1;size_t at=0;int64_t total=0;network_font_native::Collection collection(font);
        while(at<text.size&&text.data[at]){
            int32_t code=0;s=next(text,at,code);if(s!=Status::Ok||!code)return Status::UnsupportedText;
            network_font_native::Glyph g;const auto gs=collection.lookup(code,g);
            if(gs==FS::Missing)return Status::MissingTruncationGlyph;
            if(gs!=FS::Ok)return Status::InvalidFont;
            const uint16_t raw=uint16_t(uint32_t(int32_t(g.metrics[6]))<<4);int16_t short_advance;std::memcpy(&short_advance,&raw,2);
            const int32_t advance=int32_t(short_advance)+(code<128?p.spacing:0);
            total+=int32_t(float(advance)*p.scale);
            if(total<INT32_MIN||total>INT32_MAX)return Status::UnsupportedGeometry;
            if(int64_t(available)-ending.width<total||at==text.size||!text.data[at])break;
        }
        r.byte_limit=uint32_t(at);
    }
    if(p.mode==0){
        r.x=p.x+p.bias+p.border+p.pad_x+p.left;r.y=p.y+p.bias+p.border+p.pad_y+p.top;
        r.resized=1;r.resized_width=r.width+2*(p.pad_x+p.border)+p.right+p.left;
        r.resized_height=r.height+2*(p.pad_y+p.border)+p.bottom+p.top;
    }else if(p.mode==1){
        if(p.horizontal==1&&!r.truncated)r.x=p.x+p.bias+((p.width-r.width)>>1);
        else if(p.horizontal==2&&!r.truncated)r.x=p.x+p.bias+p.width-p.border-p.pad_x-p.right-r.width;
        else r.x=p.x+p.left+p.border+p.bias+p.pad_x;
        if(p.vertical==3)r.y=p.y+p.bias+p.border+p.pad_y;
        else if(p.vertical==4)r.y=p.y+p.bias+p.height-p.border-p.pad_y-r.height;
        else r.y=p.y+p.bias+((p.height-r.height)>>1);
    }
    output=r;return Status::Ok;
}
}
