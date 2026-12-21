#ifndef EQOA_FRONTEND_RUNTIME_PLATFORM_INPUT_HPP
#define EQOA_FRONTEND_RUNTIME_PLATFORM_INPUT_HPP
#include "../../front_end_fidelity/native/title_input.hpp"
#include <cstdint>
#include <cstddef>

namespace eqoa_runtime_xbox {
enum Button : std::uint32_t {
    A = 1u << 0, B = 1u << 1,
    Left = 1u << 2, Right = 1u << 3, Up = 1u << 4, Down = 1u << 5,
    Start = 1u << 6, Back = 1u << 7
};

// Standard original-Xbox gamepad input report from the existing nxdk XID driver.
// Only an actual complete successful report establishes sample validity. Face
// threshold >0x20 follows the already-installed nxdk SDL backend; this is an
// Xbox adaptation, not a claim about the original PS2 pressure calibration.
inline bool decode_xid_buttons(const std::uint8_t* report, std::size_t length,
                               bool transfer_succeeded, std::uint32_t& output) {
    if (!transfer_succeeded || !report || length != 20 || report[0] != 0 || report[1] != 20)
        return false;
    const unsigned digital = unsigned(report[2]) | (unsigned(report[3]) << 8);
    std::uint32_t held = 0;
    if (report[4] > 0x20) held |= A;
    if (report[5] > 0x20) held |= B;
    if (digital & 0x0001) held |= Up;
    if (digital & 0x0002) held |= Down;
    if (digital & 0x0004) held |= Left;
    if (digital & 0x0008) held |= Right;
    if (digital & 0x0010) held |= Start;
    if (digital & 0x0020) held |= Back;
    output = held;
    return true;
}

// This is a held-state adapter, not an edge generator. The recovered SETUP
// dispatcher owns its cache, source-order edges and synchronous focus changes.
// Failed/absent reads leave the destination untouched. In particular, unplugging
// a pad does not manufacture released buttons, and reconnecting does not clear
// the original cache or suppress a genuine first successful held sample.
inline bool map_pad_sample(std::uint32_t held, bool read_succeeded,
                           eqoa_frontend::OriginalPadSample& output) {
    if (!read_succeeded) return false;
    eqoa_frontend::OriginalPadSample sample;
    sample.component[4] = (held & B) ? 1.0f : 0.0f;     // Triangle / Back
    sample.component[6] = (held & A) ? 1.0f : 0.0f;     // Cross / Select
    sample.component[8] = (held & Left) ? 1.0f : 0.0f;
    sample.component[9] = (held & Right) ? 1.0f : 0.0f;
    sample.component[10] = (held & Up) ? 1.0f : 0.0f;
    sample.component[11] = (held & Down) ? 1.0f : 0.0f;
    sample.component[16] = (held & Start) ? 1.0f : 0.0f;
    sample.component[17] = (held & Back) ? 1.0f : 0.0f;  // Select identity
    output = sample;
    return true;
}
} // namespace eqoa_runtime_xbox
#endif
