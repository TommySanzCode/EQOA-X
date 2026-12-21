#pragma once
#include <cstdint>
namespace eqoa_frontend { namespace movie_audio {
// Dry movie-only SPU2 reference-model output for original register settings.
// Not measured PS2 PCM parity. No resampling, envelope, pan or added gain.
std::int16_t dry_pcm_sample(std::int16_t sample);
}}
