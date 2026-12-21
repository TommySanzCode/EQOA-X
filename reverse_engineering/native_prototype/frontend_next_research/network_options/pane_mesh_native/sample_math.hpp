#pragma once
#include <cstdint>
namespace eqoa::ntgui_pane_mesh::detail {
// Internal finite domain: integer radius in[-65535,65535], source table word
// zero or normal magnitude<=1, exponent>=113. Radius is exactly binary32.
// Round the integer significand product to nearest/even24 bits, then truncate
// the finite binary32 result to integer. No host float or trigonometry.
inline std::int32_t sample_product(std::int32_t radius,std::uint32_t word) noexcept {
 const auto exponent=(word>>23)&255;if(!exponent)return 0;
 std::uint64_t p=std::uint64_t(radius<0?-std::int64_t(radius):radius)*((word&0x7fffff)|0x800000);unsigned bits=0;for(auto v=p;v;v>>=1)++bits;const unsigned shift=bits>24?bits-24:0;
 if(shift){const auto low=p&((std::uint64_t(1)<<shift)-1),half=std::uint64_t(1)<<(shift-1);p>>=shift;if(low>half||(low==half&&(p&1)))++p;}
 const int power=int(exponent)-150+int(shift);const auto magnitude=power<0?p>>unsigned(-power):p<<unsigned(power);auto out=std::int32_t(magnitude);if((radius<0)!=bool(word>>31))out=-out;return out;
}
}
