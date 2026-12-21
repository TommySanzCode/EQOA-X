#include <cstddef>
#include <cstdint>
#include <cstring>
#include <emmintrin.h>

// Test-only independent SSE2 lane formulation of the pinned GS reference's
// modulate16<1>, clamp8 and ALPHA0x44 stages. Not the complete GS scanline.
namespace {
__m128i load_rgba(const uint8_t* p) {
    uint32_t word;std::memcpy(&word,p,4);
    return _mm_unpacklo_epi8(_mm_cvtsi32_si128(int32_t(word)),_mm_setzero_si128());
}
__m128i clamp8(__m128i p) {
    return _mm_unpacklo_epi8(_mm_packus_epi16(p,_mm_setzero_si128()),_mm_setzero_si128());
}
}
extern "C" __declspec(dllexport) void raster_reference_shade(const uint8_t* inputs,uint8_t* outputs,size_t count) {
    for(size_t i=0;i<count;++i) {
        const __m128i texture=load_rgba(inputs+12*i),color=load_rgba(inputs+12*i+4),dest=load_rgba(inputs+12*i+8);
        const __m128i source=clamp8(_mm_mulhi_epi16(_mm_slli_epi16(texture,2),_mm_slli_epi16(color,7)));
        const int alpha=_mm_extract_epi16(source,3);
        const __m128i scaled=_mm_mulhi_epi16(_mm_slli_epi16(_mm_sub_epi16(source,dest),2),_mm_set1_epi16(int16_t(alpha*128)));
        const __m128i blended=_mm_packus_epi16(_mm_add_epi16(dest,scaled),_mm_setzero_si128());
        uint32_t word=uint32_t(_mm_cvtsi128_si32(blended));word=(word&0xffffff)|(uint32_t(alpha)<<24);
        std::memcpy(outputs+4*i,&word,4);
    }
}
extern "C" __declspec(dllexport) void raster_reference_filter(const uint8_t* taps,uint32_t fx,uint32_t fy,uint8_t* output) {
    const __m128i a=load_rgba(taps),b=load_rgba(taps+4),c=load_rgba(taps+8),d=load_rgba(taps+12);
    const __m128i x=_mm_set1_epi16(int16_t(fx)),y=_mm_set1_epi16(int16_t(fy));
    const __m128i top=_mm_add_epi16(a,_mm_srai_epi16(_mm_mullo_epi16(_mm_sub_epi16(b,a),x),4));
    const __m128i bottom=_mm_add_epi16(c,_mm_srai_epi16(_mm_mullo_epi16(_mm_sub_epi16(d,c),x),4));
    const __m128i result=_mm_add_epi16(top,_mm_srai_epi16(_mm_mullo_epi16(_mm_sub_epi16(bottom,top),y),4));
    const uint32_t word=uint32_t(_mm_cvtsi128_si32(_mm_packus_epi16(result,_mm_setzero_si128())));std::memcpy(output,&word,4);
}
