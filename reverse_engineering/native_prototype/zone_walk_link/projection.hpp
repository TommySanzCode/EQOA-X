#ifndef EQOA_ROOM_WALK_PROJECTION_HPP
#define EQOA_ROOM_WALK_PROJECTION_HPP
// Original SUPPORT VIRaster::Frustum (0x81c5a8..0x81c638) and the VICamera::Init
// argument arithmetic (0x838af8) that feeds it, plus the row-vector 4x4 product
// that SUPPORT VIMatrix44::Mul (0x80c520) evaluates with VU0 macro instructions.
// The Frustum store order and grouping follow the decompiled scalar FPU words.
// The product is arithmetic authored from the decompiled vmulabc/vmaddabc/
// vmaddbc sequence (row i of the result = sum_k a[i][k] * row_k(b)); PS2 VU0
// accumulation order and rounding are not reproduced by an instruction oracle.
#include "../heading_math/heading.hpp"
#include <cmath>
namespace eqoa_room_walk_projection {
struct Matrix {std::uint32_t words[16]{};float f(unsigned i)const{return eqoa_heading_math::number(words[i]);}void setf(unsigned i,float v){words[i]=eqoa_heading_math::bits(v);}};
// VIRaster::Frustum(matrix, left, right, top, bottom, near, far): the raster
// object is unused by the original routine; only the matrix words are written.
inline void frustum(Matrix& m,float left,float right,float top,float bottom,float near_value,float far_value){
    m.words[0x3c/4]=0;m.words[0x2c/4]=0x3f800000u;m.words[1]=0;m.words[2]=0;m.words[3]=0;m.words[4]=0;m.words[6]=0;m.words[7]=0;m.words[0x30/4]=0;m.words[0x34/4]=0;
    m.setf(0x24/4,(top+bottom)/(top-bottom));
    m.setf(0x14/4,(near_value+near_value)/(top-bottom));
    m.setf(0x20/4,(right+left)/(right-left));
    m.setf(0x38/4,(far_value*-2.0f*near_value)/(far_value-near_value));
    m.setf(0x28/4,(far_value+near_value)/(far_value-near_value));
    m.setf(0,(near_value+near_value)/(right-left));
}
// VICamera::Init: t = tanf(fov_degrees * 0.017453292f * 0.5f); Frustum(m,
// -t*near*aspect, t*near*aspect, t*near, -t*near, near, far). tanf is the BOOT
// libm routine on the PS2; the host/Xbox tanf is a declared substitute.
inline bool init_projection(Matrix& m,float fov_degrees,float aspect,float near_value,float far_value){
    if(!eqoa_heading_math::finite(fov_degrees)||!eqoa_heading_math::finite(aspect)||!eqoa_heading_math::finite(near_value)||!eqoa_heading_math::finite(far_value))return false;
    if(!(near_value>0.0f)||!(far_value>near_value)||!(aspect>0.0f)||!(fov_degrees>0.0f)||!(fov_degrees<180.0f))return false;
    const float t=std::tan(fov_degrees*0.017453292f*0.5f);
    if(!eqoa_heading_math::finite(t)||!(t>0.0f))return false;
    frustum(m,-t*near_value*aspect,t*near_value*aspect,t*near_value,-t*near_value,near_value,far_value);return true;
}
// VIMatrix44::Mul(result, a, b): result = a * b with row vectors (v * a * b).
inline void multiply(Matrix& out,const Matrix& a,const Matrix& b){
    Matrix r;
    for(unsigned i=0;i<4;++i)for(unsigned j=0;j<4;++j){
        float acc=a.f(i*4+0)*b.f(0*4+j);acc=acc+a.f(i*4+1)*b.f(1*4+j);acc=acc+a.f(i*4+2)*b.f(2*4+j);acc=acc+a.f(i*4+3)*b.f(3*4+j);r.setf(i*4+j,acc);
    }
    out=r;
}
}
#endif
