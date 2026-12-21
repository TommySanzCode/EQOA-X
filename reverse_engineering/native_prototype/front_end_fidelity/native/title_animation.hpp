#ifndef EQOA_FRONTEND_TITLE_ANIMATION_HPP
#define EQOA_FRONTEND_TITLE_ANIMATION_HPP
#include <cstdint>

namespace eqoa_frontend {
struct AnimationBurst { std::int32_t count, x, y; };
struct AnimationState {
    std::uint32_t sequence_phase, parity;
    std::int32_t island_phase, crossfade_phase;
    AnimationBurst burst[8];
    std::int32_t ship_count;
    std::uint32_t ship_direction;
    std::int32_t atlas4_count, atlas4_position;
};
struct AnimationDrawCommand {
    std::uint32_t resourceHash, flags;
    std::int32_t blend;
    float alpha, dstX, dstY;
    std::int32_t srcX, srcY, width, height;
    bool materialQuad;
};
// Required host dependencies. random must return a nonnegative int32 value;
// sine must return a finite binary32 sine result. No host RNG or math fallback.
// emit consumes each command synchronously, in original draw order.
struct AnimationCallbacks {
    std::int32_t (*random)(void*);
    float (*sine)(float, void*);
    void (*emit)(const AnimationDrawCommand&, void*);
    void *randomContext, *sineContext, *emitContext;
};
struct AnimationStepResult {
    bool valid, processed;
    std::uint32_t command_count, random_calls, sine_calls;
};
struct AnimationResetResult {
    bool valid;
    std::uint32_t random_calls;
    std::int32_t shared_bird_delay;
};
// Static/BSS initial state is distinct from the title reset callback.
AnimationState animation_cold_start();
// SETUP+0x4bf8 Frontiers fields plus the shared reset's one RNG call. Only the
// random callback is required. shared_bird_delay reports (random&255)+150;
// this clear-bit-branch state does not otherwise participate in Frontiers draw.
// Preserves phase globals and burst positions. The shared clock read and other
// clear-bit-branch fields are outside this module.
AnimationResetResult animation_reset(AnimationState&, const AnimationCallbacks&);
// SETUP+0x53c0 Frontiers branch only. Mask low bits represent the four atlas
// handles being != -1. Any missing atlas is an original no-op (processed=false).
// State must be produced by cold_start/reset/step, or be within the documented
// reachable counter domain. A missing callback rejects before any change.
AnimationStepResult animation_step(AnimationState&, bool draw_enabled,
                                  std::uint32_t loaded_atlas_mask,
                                  const AnimationCallbacks&);
}
#endif
