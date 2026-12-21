#pragma once
#include <cstdint>
namespace eqoa_frontend {
struct Fade {float value=0,target=0,rate=0;std::int64_t last_time=0;};
void fade_initialize(Fade&,float initial,std::int64_t now);
// Original duration in seconds; zero changes current+target immediately.
void fade_set(Fade&,float target,float seconds);
// Original timer units:delta converted to binary32 and multiplied by0.001.
// Host binary32 model, with explicit operation boundaries and source clamps.
float fade_advance(Fade&,std::int64_t now);
}
