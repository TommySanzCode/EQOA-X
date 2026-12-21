#include "input.hpp"

namespace eqoa_frontend { namespace ntgui_input {

void configure(Configuration& config, std::uint32_t polarity) noexcept {
    if (polarity) {
        config.primary = Cross;
        config.secondary = Circle;
        config.polarity_flag = 1;
    } else {
        config.primary = Circle;
        config.secondary = Cross;
    }
}

ProviderSample provider_sample(ProviderState& state, std::uint64_t packed,
                               bool external_service_active) noexcept {
    const std::uint32_t held = static_cast<std::uint32_t>(packed >> 16) & 0xffffu;
    if (external_service_active) {
        state.suppression_latch = 1;
        return {0, true};
    }
    if (state.suppression_latch) {
        if (!held) state.suppression_latch = 0;
        return {0, false};
    }
    return {held, false};
}

bool report_read_allowed(std::int32_t driver_state) noexcept {
    return driver_state == 2 || driver_state == 6;
}

std::uint32_t report_held(std::int32_t driver_state, std::uint8_t status,
                         std::uint8_t mode, std::uint8_t byte2,
                         std::uint8_t byte3) noexcept {
    if (!report_read_allowed(driver_state) || status || (mode != 0x41 && mode != 0x73))
        return 0;
    return ~((static_cast<std::uint32_t>(byte2) << 8) | byte3) & 0xffffu;
}

void sample(Sampler& state, std::uint32_t supplied_held) noexcept {
    constexpr std::uint32_t masks[5] = {Up, Down, Left, Right, Circle};
    state.previous = state.current;
    state.current = supplied_held;
    state.repeat = 0;
    for (unsigned i = 0; i != 5; ++i) {
        state.counters[i] = (supplied_held & masks[i]) ? state.counters[i] + 1u : 0u;
        if (!state.repeat && state.counters[i] >= 20u) state.repeat = masks[i];
    }
}

void begin_auxiliary_sample(Auxiliary& state) noexcept {
    state.previous = state.current;
    state.current = 0;
}

Observation observe(const Sampler& sampler, const Auxiliary& auxiliary,
                    const Configuration& config, bool navigation_mode,
                    bool animation_blocked) noexcept {
    const auto current = sampler.current | auxiliary.current;
    const auto previous = sampler.previous | auxiliary.previous;
    const bool primary = (current & config.primary) != 0;
    const bool old_primary = (previous & config.primary) != 0;
    Direction direction = Direction::None;
    if (navigation_mode && !animation_blocked && !(current & Circle) &&
        ((sampler.repeat & Directions) || (!(previous & Directions) && (current & Directions)))) {
        // Unlike repeat priority, request selection checks Down first. If a
        // caller supplies a stale directional repeat with no current direction,
        // the original final arm still requests Left; do not silently repair it.
        direction = (current & Down) ? Direction::Down :
                    (current & Up) ? Direction::Up :
                    (current & Right) ? Direction::Right : Direction::Left;
    }
    return {current, previous, sampler.repeat, current & Directions,
            primary, (current & config.secondary) != 0, (current & Triangle) != 0,
            primary && !old_primary, old_primary && !primary,
            (current & Triangle) && !(previous & Triangle), primary ? 1u : 0u,
            direction};
}

PointerEdges pointer_edges(std::uint32_t previous, std::uint32_t current) noexcept {
    const auto changed = previous ^ current;
    return {changed & current, changed & previous};
}

bool release_inside_activates(std::uint16_t pointer_event, bool hit_inside,
                             bool callback_registered) noexcept {
    return (pointer_event == 8 || pointer_event == 9 || pointer_event == 10) &&
           hit_inside && callback_registered;
}

} }
