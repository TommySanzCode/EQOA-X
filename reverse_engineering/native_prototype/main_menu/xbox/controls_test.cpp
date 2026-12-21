#include "controls.hpp"
#include "presentation.hpp"
#include <cstdio>
#include <cstdlib>
#include <limits>

using namespace eqoa_menu_xbox;
unsigned checks = 0;
void require(bool ok, const char* message) {
    ++checks;
    if (!ok) { std::fprintf(stderr, "control check failed: %s\n", message); std::exit(1); }
}
bool any(const eqoa_menu::InputFrame& f) {
    return f.up || f.down || f.left || f.right || f.confirm || f.back || f.start;
}
int main() {
    eqoa_menu::MenuState base{}, changed{};
    require(same_visible_state(base, changed), "initial visible state identical");
    changed.elapsed = 2.0f;
    require(same_visible_state(base, changed), "elapsed time does not repaint static menu");
    changed.screen = eqoa_menu::Screen::Main;
    require(!same_visible_state(base, changed), "screen change repaints");
    changed = base; changed.selected = 1;
    require(!same_visible_state(base, changed), "selection change repaints");
    changed = base; changed.option = 1;
    require(!same_visible_state(base, changed), "option change repaints");
    changed = base; changed.brightness = 90;
    require(!same_visible_state(base, changed), "brightness change repaints");
    changed = base; changed.controller_connected = false;
    require(!same_visible_state(base, changed), "controller change repaints");
    Controls c{};
    auto f = c.sample(Confirm | Down, false, 0.016f);
    require(!any(f) && !f.controller_connected, "disconnected input ignored");
    f = c.sample(Confirm | Down, true, 0.016f);
    require(!any(f) && f.controller_connected, "held reconnect suppressed");
    for (int i = 0; i < 20; ++i)
        require(!any(c.sample(Confirm | Down, true, 0.1f)), "held reconnect never repeats");
    c.sample(0, true, 0.016f);
    f = c.sample(Confirm | Back | Start, true, 0.016f);
    require(f.confirm && f.back && f.start, "confirm back and start edges");
    for (int i = 0; i < 20; ++i)
        require(!any(c.sample(Confirm | Back | Start, true, 0.1f)), "actions never repeat");
    c.sample(0, true, 0);
    require(c.sample(Down, true, 0).down, "direction initial edge");
    require(!c.sample(Down, true, .1f).down, "repeat wait 100 ms");
    require(!c.sample(Down, true, .1f).down, "repeat wait 200 ms");
    require(!c.sample(Down, true, .1f).down, "repeat wait 300 ms");
    require(c.sample(Down, true, .051f).down, "first repeat after 350 ms");
    require(!c.sample(Down, true, .1f).down, "repeat interval wait");
    require(c.sample(Down, true, .021f).down, "next repeat after 120 ms");
    require(!any(c.sample(Up | Down, true, .1f)), "vertical opposition is neutral");
    require(c.sample(Up, true, 0).up, "leaving opposition starts fresh edge");
    require(!any(c.sample(Left | Right, true, .1f)), "horizontal opposition is neutral");
    require(c.sample(Right, true, 0).right, "horizontal fresh edge");
    f = c.sample(0, false, .016f);
    require(!any(f) && !c.connected, "disconnect resets state");
    require(!any(c.sample(Right | Back, true, .016f)), "replacement held keys blocked");
    c.sample(0, true, 0);
    require(c.sample(Right | Back, true, 0).right, "replacement release enables edges");
    require(c.sample(0, true, 99).dt == .1f, "large dt clamps");
    require(c.sample(0, true, -1).dt == 0, "negative dt clamps");
    require(c.sample(0, true, std::numeric_limits<float>::quiet_NaN()).dt == 0, "NaN dt clamps");
    require(c.sample(0, true, std::numeric_limits<float>::infinity()).dt == .1f, "infinite dt clamps");
    for (unsigned direction = 0; direction < 4; ++direction) {
        Controls fresh{};
        fresh.sample(0, true, 0);
        unsigned events = 0;
        for (unsigned frame = 0; frame <= 60; ++frame) {
            const auto step = fresh.sample(1u << direction, true, 1.0f / 60.0f);
            events += step.up || step.down || step.left || step.right;
        }
        require(events >= 6 && events <= 7, "one second directional repeat cadence");
    }
    std::printf("{\"status\":\"passed\",\"checks\":%u}\n", checks);
    return 0;
}
