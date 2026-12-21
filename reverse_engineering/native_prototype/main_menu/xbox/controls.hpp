#ifndef EQOA_MENU_XBOX_CONTROLS_HPP
#define EQOA_MENU_XBOX_CONTROLS_HPP

#include "../menu_core.hpp"
#include <stdint.h>

namespace eqoa_menu_xbox {
enum Button : uint32_t {
    Up = 1u << 0, Down = 1u << 1, Left = 1u << 2, Right = 1u << 3,
    Confirm = 1u << 4, Back = 1u << 5, Start = 1u << 6
};

// This state is independent of SDL so attach/detach and repeat semantics can be
// exercised by the host test. Button state from a newly attached controller is
// blocked until release: plugging in a held A cannot accidentally enter a menu.
struct Controls {
    bool connected = false;
    uint32_t previous = 0;
    uint32_t blocked = 0;
    float remaining[4] = {};

    eqoa_menu::InputFrame sample(uint32_t held, bool attached, float elapsed) {
        eqoa_menu::InputFrame out{};
        out.controller_connected = attached;
        out.dt = elapsed >= 0.0f && elapsed <= 0.1f ? elapsed :
                 elapsed > 0.1f ? 0.1f : 0.0f;
        held &= 0x7fu;
        if (!attached) {
            connected = false;
            previous = blocked = 0;
            for (unsigned i = 0; i < 4; ++i) remaining[i] = 0.0f;
            return out;
        }
        if (!connected) {
            connected = true;
            blocked = held;
        }
        blocked &= held;
        held &= ~blocked;
        if ((held & (Up | Down)) == (Up | Down)) held &= ~(Up | Down);
        if ((held & (Left | Right)) == (Left | Right)) held &= ~(Left | Right);
        uint32_t events = held & ~previous;
        for (unsigned i = 0; i < 4; ++i) {
            const uint32_t bit = 1u << i;
            if (!(held & bit)) {
                remaining[i] = 0.0f;
            } else if (events & bit) {
                remaining[i] = 0.35f;
            } else {
                remaining[i] -= out.dt;
                if (remaining[i] <= 0.0f) {
                    events |= bit;
                    remaining[i] += 0.12f;
                }
            }
        }
        previous = held;
        out.up = (events & Up) != 0;
        out.down = (events & Down) != 0;
        out.left = (events & Left) != 0;
        out.right = (events & Right) != 0;
        out.confirm = (events & Confirm) != 0;
        out.back = (events & Back) != 0;
        out.start = (events & Start) != 0;
        return out;
    }
};
}
#endif
