#include "font.hpp"
#include <new>
#include <cstring>
using namespace eqoa::network_font_native;
#define EXPORT extern "C" __declspec(dllexport)
EXPORT uint32_t native_lookup(const uint8_t* data,size_t bytes,int32_t code,uint64_t* output) {
    Collection font({data,bytes});Glyph g;const auto status=font.lookup(code,g);
    if(status==Status::Ok){output[0]=g.face;output[1]=g.index;output[2]=g.bitmap;output[3]=g.metrics_offset;output[4]=g.palette;output[5]=g.stride;output[6]=g.width;output[7]=g.height;output[8]=g.bpp;for(unsigned i=0;i<8;++i)output[9+i]=uint64_t(int64_t(g.metrics[i]));}
    return uint32_t(status);
}
EXPORT uint32_t native_cell(const uint8_t* data,size_t bytes,int32_t code,uint8_t* output,size_t capacity,uint64_t* info,uint32_t forge) {
    Collection font({data,bytes});Glyph g;auto status=font.lookup(code,g);if(status!=Status::Ok)return uint32_t(status);
    if(forge==1)++g.width;else if(forge==2)g.owner=nullptr;else if(forge==3)++g.metrics[0];
    Cell cell;status=font.upload_cell(g,output,capacity,cell);
    if(status==Status::Ok){info[0]=cell.width;info[1]=cell.height;info[2]=cell.bytes;}
    return uint32_t(status);
}
EXPORT uint32_t native_palette(const uint8_t* data,size_t bytes,int32_t code,uint8_t* output,size_t capacity) {
    Collection font({data,bytes});Glyph g;const auto status=font.lookup(code,g);return uint32_t(status==Status::Ok?font.palette_rgba(g,output,capacity):status);
}
EXPORT uint32_t native_cursor(const uint8_t* data,size_t bytes,size_t cursor,uint32_t rewind,uint64_t* output) {
    CursorResult result{123,456};const auto status=rewind?rewind_utf8({data,bytes},cursor,result):next_utf8({data,bytes},cursor,result);
    output[0]=uint64_t(int64_t(result.code));output[1]=result.cursor;return uint32_t(status);
}
// Host test only. Production font.cpp has no temporary cell array.
EXPORT uint32_t native_alias_checks(const uint8_t* data,size_t bytes) {
    Collection font({data,bytes});Glyph source;if(font.lookup(65,source)!=Status::Ok)return 0;
    alignas(Glyph) uint8_t storage[2048]{};auto* glyph=new(storage)Glyph(source);Cell cell;
    uint32_t passed=0;
    if(font.upload_cell(*glyph,storage,sizeof storage,cell)==Status::InvalidOwnedInput&&std::memcmp(glyph,&source,sizeof source)==0)++passed;
    if(font.palette_rgba(*glyph,storage,sizeof storage)==Status::InvalidOwnedInput&&std::memcmp(glyph,&source,sizeof source)==0)++passed;
    glyph->~Glyph();
    auto* info=new(storage)Cell();
    if(font.upload_cell(source,storage,sizeof storage,*info)==Status::InvalidOwnedInput&&info->bytes==0)++passed;
    info->~Cell();return passed;
}
