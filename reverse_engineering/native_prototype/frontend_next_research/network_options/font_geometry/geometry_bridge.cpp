#include "geometry.hpp"
#include <iostream>
using namespace eqoa::network_font;
static float word_float(uint32_t n){float f;std::memcpy(&f,&n,4);return f;}
static void read(float& f){uint32_t n;std::cin>>n;f=word_float(n);}
int main(){unsigned cases;std::cin>>cases;for(unsigned n=0;n<cases;++n){Input in;for(auto& m:in.metric){int v;std::cin>>v;m=int16_t(v);}std::cin>>in.width>>in.height>>in.cell_width>>in.cell_height>>in.atlas_width>>in.tw>>in.th>>in.slot;read(in.face_x);read(in.face_y);for(auto* matrix:{&in.glyph,&in.projection})for(auto& c:matrix->column)for(float& f:c.v)read(f);for(float& f:in.position.v)read(f);for(float& f:in.color.v)read(f);std::cin>>in.advance_override;read(in.extra_advance);Output out;const bool ok=geometry(in,out);std::cout<<unsigned(ok);if(ok){std::cout<<' '<<out.clamp<<' '<<out.gif_tag<<' '<<out.gif_registers;for(float f:out.position.v)std::cout<<' '<<bits(f);for(auto& v:out.vertex){for(float f:v.stq)std::cout<<' '<<bits(f);for(auto w:v.rgba)std::cout<<' '<<w;for(auto w:v.xyz)std::cout<<' '<<w;}}std::cout<<'\n';}return 0;}
