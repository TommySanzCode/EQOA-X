#pragma once
#include <cstdint>

namespace eqoa_frontend { namespace ntgui_input {

constexpr std::uint32_t Up = 0x1000, Down = 0x4000;
constexpr std::uint32_t Left = 0x8000, Right = 0x2000, Directions = 0xf000;
constexpr std::uint32_t Cross = 0x40, Circle = 0x20, Triangle = 0x10;

struct Configuration {
    std::uint32_t primary = Cross;
    std::uint32_t secondary = Circle;
    std::uint32_t polarity_flag = 0;
};
// The argument is the original setter's already-masked flags&8 value.
// Its zero arm deliberately preserves the old polarity flag.
void configure(Configuration& config, std::uint32_t polarity) noexcept;

struct ProviderState { std::uint32_t suppression_latch = 0; };
struct ProviderSample {
    std::uint32_t held;
    bool forward_packed_to_service;
};
// Caller owns the actual port read and external-service call. Only held lane
// 16..31 is consumed; the packed lower repeat lane is intentionally discarded.
ProviderSample provider_sample(ProviderState& state, std::uint64_t packed,
                               bool external_service_active) noexcept;
bool report_read_allowed(std::int32_t driver_state) noexcept;
std::uint32_t report_held(std::int32_t driver_state, std::uint8_t status,
                         std::uint8_t mode, std::uint8_t byte2,
                         std::uint8_t byte3) noexcept;

struct Sampler {
    std::uint32_t current = 0;
    std::uint32_t previous = 0;
    std::uint32_t repeat = 0;
    // Original priority: Up, Down, Left, Right, Circle.
    std::uint32_t counters[5] = {};
};
// One call is one original input sample, not an elapsed-time interval.
// Pass zero for the original null-provider case.
void sample(Sampler& state, std::uint32_t supplied_held) noexcept;

struct Auxiliary { std::uint32_t current = 0, previous = 0; };
// Call at the original auxiliary-update boundary; caller fills current after
// this operation. Auxiliary bits do not increment the raw repeat counters.
void begin_auxiliary_sample(Auxiliary& state) noexcept;

enum class Direction : std::int32_t { None = -1, Left = 0, Right = 1, Up = 2, Down = 3 };
struct Observation {
    std::uint32_t current, previous, repeat, direction_held;
    bool primary_held, secondary_held, triangle_held;
    bool primary_pressed, primary_released, triangle_pressed;
    std::uint32_t primary_pointer_button;
    Direction navigation;
};
// Returns only a request for the original geometric navigation service.
// It neither selects a row nor captures, focuses or activates a widget.
Observation observe(const Sampler& sampler, const Auxiliary& auxiliary,
                    const Configuration& config, bool navigation_mode,
                    bool animation_blocked) noexcept;

struct PointerEdges { std::uint32_t pressed, released; };
PointerEdges pointer_edges(std::uint32_t previous, std::uint32_t current) noexcept;
// Caller must first perform original capture/routing/eligibility checks and
// hit-test the actual widget. This is only core handler 0x14e434's predicate
// for invoking an already-registered 0x58 callback (pointer events 8/9/10).
bool release_inside_activates(std::uint16_t pointer_event, bool hit_inside,
                             bool callback_registered) noexcept;

} }
