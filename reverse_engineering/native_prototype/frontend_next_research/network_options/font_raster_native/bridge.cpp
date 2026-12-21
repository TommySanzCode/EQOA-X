#include "raster.hpp"
#include "../font_native/font.hpp"
#include <cstring>
using namespace eqoa;
extern "C" {
__declspec(dllexport) void raster_draw(const network_font::Output* f,const network_font_raster::Cell* c,
 const network_font_raster::Context* x,const network_font_raster::Target* t,network_font_raster::Result* out) {
    *out=network_font_raster::draw(*f,*c,*x,*t);
}
__declspec(dllexport) void raster_sample(const network_font_raster::Cell* c,int32_t u,int32_t v,network_font_raster::Sample* out) {
    *out=network_font_raster::sample(*c,u,v);
}
__declspec(dllexport) void raster_shade(const uint8_t* inputs,uint8_t* outputs,size_t count) {
    for(size_t i=0;i<count;++i) {
        network_font_raster::Color a,b,c;std::memcpy(a.c,inputs+12*i,4);std::memcpy(b.c,inputs+12*i+4,4);std::memcpy(c.c,inputs+12*i+8,4);
        const auto result=network_font_raster::shade(a,b,c);std::memcpy(outputs+4*i,result.c,4);
    }
}
__declspec(dllexport) uint32_t raster_source_glyph(const uint8_t* font,size_t bytes,int32_t code,uint32_t slot,
 uint8_t* packed,size_t packed_bytes,uint8_t* palette,const uint8_t* color,float x,float y,float scale,
 network_font_raster::Cell* cell,network_font::Output* output) {
    network_font_native::Collection collection({font,bytes});network_font_native::Glyph glyph;
    auto status=collection.lookup(code,glyph);if(status!=network_font_native::Status::Ok)return uint32_t(status);
    network_font_native::Cell layout;
    status=collection.upload_cell(glyph,packed,packed_bytes,layout);if(status!=network_font_native::Status::Ok)return uint32_t(status);
    status=collection.palette_rgba(glyph,palette,64);if(status!=network_font_native::Status::Ok)return uint32_t(status);
    *cell={packed,layout.bytes,palette,64,layout.width,layout.height,uint32_t(glyph.width),uint32_t(glyph.height),
           slot%(128/layout.width)*layout.width,slot/(128/layout.width)*layout.height};
    network_font::Input in;std::memcpy(in.metric,glyph.metrics,sizeof(in.metric));
    in.width=uint16_t(glyph.width);in.height=uint16_t(glyph.height);in.cell_width=uint16_t(layout.width);in.cell_height=uint16_t(layout.height);in.slot=uint16_t(slot);
    in.glyph=network_font::identity();in.projection=network_font::identity();in.projection.column[3].v[0]=1728;in.projection.column[3].v[1]=1824;
    in.position.v[0]=x;in.position.v[1]=y;in.face_x=scale;in.face_y=scale;
    for(unsigned k=0;k<4;++k)in.color.v[k]=float(color[k])/128.0f;
    return network_font::geometry(in,*output)?0:100;
}
}
