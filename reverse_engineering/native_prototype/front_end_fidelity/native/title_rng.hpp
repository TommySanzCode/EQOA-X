#ifndef EQOA_FRONTEND_TITLE_RNG_HPP
#define EQOA_FRONTEND_TITLE_RNG_HPP
#include <cstdint>

namespace eqoa_frontend {
// BOOT srand 0x131EE8 and rand 0x131EF8, not the host C library generator.
// The full frontend must share this state across all original users and seed it
// at the original point. A seed supplied by a host test proves neither of those.
struct OriginalRandState { std::uint32_t value; };

inline void original_srand(OriginalRandState &state, std::uint32_t seed) {
    state.value = seed;
}

inline std::int32_t original_rand(OriginalRandState &state) {
    state.value = state.value * UINT32_C(0x41c64e6d) + UINT32_C(0x3039);
    return static_cast<std::int32_t>(state.value & UINT32_C(0x7fffffff));
}
}
#endif
