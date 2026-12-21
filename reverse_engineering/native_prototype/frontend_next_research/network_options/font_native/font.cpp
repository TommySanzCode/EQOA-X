#include "font.hpp"
#include <cstring>
#include <limits>

namespace eqoa::network_font_native {
static bool overlaps(const void* a,size_t as,const void* b,size_t bs) {
    if(!as||!bs)return false;
    const uintptr_t x=reinterpret_cast<uintptr_t>(a),y=reinterpret_cast<uintptr_t>(b);
    return x<=y?y-x<as:x-y<bs;
}
bool Collection::span(uint64_t offset,uint64_t count)const {
    return bytes_.data && bytes_.size<=std::numeric_limits<uint32_t>::max() &&
        offset<=bytes_.size && count<=bytes_.size-offset;
}
uint16_t Collection::u16(uint64_t p)const {
    return uint16_t(bytes_.data[p])|(uint16_t(bytes_.data[p+1])<<8);
}
uint32_t Collection::u32(uint64_t p)const {
    return uint32_t(u16(p))|(uint32_t(u16(p+2))<<16);
}
Status Collection::lookup(int32_t code,Glyph& result)const {
    if(overlaps(&result,sizeof result,bytes_.data,bytes_.size)||overlaps(&result,sizeof result,this,sizeof *this))return Status::InvalidOwnedInput;
    if(!span(0,0x5c))return Status::InvalidOwnedInput;
    if(u32(0)||u32(4))return Status::InvalidFont;
    const uint32_t faces=u32(0x58);
    if(faces>0x7fffffff || !span(0x5c,uint64_t(faces)*4))return Status::InvalidFont;
    for(uint32_t i=0;i<faces;++i) {
        const uint64_t face=u32(0x5c+uint64_t(i)*4);
        if(!span(face,0x58))return Status::InvalidFont;
        const uint32_t count=u32(face+0x30);
        const uint64_t ranges=face+u32(face+0x34);
        if(!count || count>0x7fffffff || !span(ranges,uint64_t(count)*16))return Status::InvalidFont;
        if(code<int32_t(u32(ranges)) || int32_t(u32(ranges+uint64_t(count-1)*16+4))<code)continue;
        int64_t low=-1,high=count;uint64_t entry=0;
        while(low+1!=high) {
            const int64_t middle=(low+high)/2;const uint64_t row=ranges+uint64_t(middle)*16;
            const int32_t start=int32_t(u32(row)),end=int32_t(u32(row+4));
            if(start>end)return Status::InvalidFont;
            if(start<=code && code<=end){entry=row;break;}
            if(code<start)high=middle;else low=middle;
        }
        if(!entry)continue;
        const uint64_t map_index=uint64_t(u32(entry+8))+uint64_t(int64_t(code)-int32_t(u32(entry)));
        const uint64_t map=face+u32(face+0x3c);
        if(map_index>=u32(face+0x38) || !span(map+map_index*2,2))return Status::InvalidFont;
        const uint16_t mapped=u16(map+map_index*2);if(mapped==0xffff)continue;
        const uint64_t index=uint64_t(u32(entry+12))+mapped;
        const uint32_t flags=u32(face+0x10),format=flags&7;
        const uint16_t bpp=uint16_t(format?format*8:4);
        const int16_t width=int16_t(u16(face+0x1c)),height=int16_t(u16(face+0x1e));
        if(width<=0||height<=0||index>=u32(face+0x28))return Status::InvalidFont;
        const uint64_t pixel_bits=uint64_t(width)*uint64_t(height)*bpp;
        const uint64_t stride=((pixel_bits/8)+15)&~uint64_t(15);
        if(stride<(pixel_bits+7)/8)return Status::InvalidFont;
        if(!stride||stride>bytes_.size||index>bytes_.size/stride)return Status::InvalidFont;
        const uint64_t bitmap=face+u32(face+0x2c)+stride*index;
        const uint64_t metric_index=flags&8?index:0;
        const uint64_t metrics=face+u32(face+0x44)+metric_index*16;
        if(metric_index>=u32(face+0x40) || !span(bitmap,stride)||!span(metrics,16))return Status::InvalidFont;
        const uint64_t palette=face+u32(face+0x54);
        if(palette>std::numeric_limits<uint32_t>::max())return Status::InvalidFont;
        Glyph g;g.owner=bytes_.data;g.code=code;g.face=uint32_t(face);g.index=uint32_t(index);
        g.bitmap=uint32_t(bitmap);g.metrics_offset=uint32_t(metrics);g.palette=uint32_t(palette);g.stride=uint32_t(stride);
        g.width=width;g.height=height;g.bpp=bpp;
        for(unsigned n=0;n<8;++n)g.metrics[n]=int16_t(u16(metrics+n*2));
        result=g;return Status::Ok;
    }
    return Status::Missing;
}
Status Collection::validate(const Glyph& glyph)const {
    if(glyph.owner!=bytes_.data)return Status::InvalidGlyph;
    Glyph original;const auto status=lookup(glyph.code,original);
    if(status!=Status::Ok)return status;
    if(glyph.face!=original.face||glyph.index!=original.index||glyph.bitmap!=original.bitmap||
       glyph.metrics_offset!=original.metrics_offset||glyph.palette!=original.palette||glyph.stride!=original.stride||
       glyph.width!=original.width||glyph.height!=original.height||glyph.bpp!=original.bpp)return Status::InvalidGlyph;
    for(unsigned i=0;i<8;++i)if(glyph.metrics[i]!=original.metrics[i])return Status::InvalidGlyph;
    return Status::Ok;
}
Status Collection::cell_layout(const Glyph& glyph,Cell& result)const {
    if(overlaps(&result,sizeof result,bytes_.data,bytes_.size)||overlaps(&result,sizeof result,&glyph,sizeof glyph)||overlaps(&result,sizeof result,this,sizeof *this))return Status::InvalidOwnedInput;
    const Status valid=validate(glyph);if(valid!=Status::Ok)return valid;
    if(glyph.bpp!=4)return Status::UnsupportedFormat;
    Cell cell;cell.width=(uint32_t(glyph.width)+9)&~7u;cell.height=(uint32_t(glyph.height)+5)&~3u;
    const uint64_t size=uint64_t(cell.width)*cell.height/2;
    if(size>std::numeric_limits<size_t>::max())return Status::InvalidOwnedInput;
    cell.bytes=size_t(size);result=cell;return Status::Ok;
}
Status Collection::upload_cell(const Glyph& glyph,uint8_t* output,size_t capacity,Cell& result)const {
    if(overlaps(&result,sizeof result,bytes_.data,bytes_.size)||overlaps(&result,sizeof result,&glyph,sizeof glyph)||overlaps(&result,sizeof result,this,sizeof *this))return Status::InvalidOwnedInput;
    Cell cell;const Status valid=cell_layout(glyph,cell);if(valid!=Status::Ok)return valid;
    if(capacity<cell.bytes)return Status::BufferTooSmall;
    if(!output||overlaps(output,cell.bytes,bytes_.data,bytes_.size)||overlaps(output,cell.bytes,&glyph,sizeof glyph)||
       overlaps(output,cell.bytes,this,sizeof *this)||overlaps(output,cell.bytes,&result,sizeof result))return Status::InvalidOwnedInput;
    std::memset(output,0,cell.bytes);
    for(uint32_t y=0;y<uint32_t(glyph.height);++y)for(uint32_t x=0;x<uint32_t(glyph.width);++x) {
        const size_t source=size_t(y)*uint32_t(glyph.width)+x;
        const uint8_t value=(bytes_.data[glyph.bitmap+source/2]>>(4*(source&1)))&15;
        const size_t destination=size_t(y+1)*cell.width+x+1;
        output[destination/2]|=uint8_t(value<<(4*(destination&1)));
    }
    result=cell;return Status::Ok;
}
Status Collection::palette_rgba(const Glyph& glyph,uint8_t* output,size_t capacity)const {
    const Status valid=validate(glyph);if(valid!=Status::Ok)return valid;
    if(glyph.bpp!=4)return Status::UnsupportedFormat;
    if(!span(glyph.palette,64))return Status::InvalidFont;
    if(capacity<64)return Status::BufferTooSmall;
    if(!output||overlaps(output,64,bytes_.data,bytes_.size)||overlaps(output,64,&glyph,sizeof glyph)||overlaps(output,64,this,sizeof *this))return Status::InvalidOwnedInput;
    std::memcpy(output,bytes_.data+glyph.palette,64);return Status::Ok;
}
Status next_utf8(Bytes text,size_t cursor,CursorResult& result) {
    if(!text.data||cursor>=text.size||overlaps(&result,sizeof result,text.data,text.size))return Status::InvalidOwnedInput;
    const size_t start=cursor;uint32_t code=text.data[cursor++];
    if(!code){result={0,start};return Status::End;}
    if(code<0x80){result={int32_t(code),cursor};return Status::Ok;}
    if(code<0xc0||code>=0xf8){result={-1,start};return Status::Malformed;}
    const unsigned count=code<0xe0?1:code<0xf0?2:3;code&=count==1?31:count==2?15:7;
    for(unsigned i=0;i<count;++i) {
        if(cursor>=text.size)return Status::InvalidOwnedInput;
        const uint8_t byte=text.data[cursor++];
        if((byte&0xc0)!=0x80){result={-1,start};return Status::Malformed;}
        code=(code<<6)|(byte&63);
    }
    result={int32_t(code),cursor};return code?Status::Ok:Status::End;
}
Status rewind_utf8(Bytes text,size_t cursor,CursorResult& result) {
    if(!text.data||cursor>text.size||overlaps(&result,sizeof result,text.data,text.size))return Status::InvalidOwnedInput;
    if(!cursor){result={-1,0};return Status::AtStart;}
    do {
        const uint8_t byte=text.data[--cursor];
        if(byte<0x80||(byte>=0xc0&&byte<0xf8))break;
    }while(cursor);
    result={0,cursor};return Status::Ok;
}
}
