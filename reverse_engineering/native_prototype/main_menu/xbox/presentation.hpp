#ifndef EQOA_MENU_XBOX_PRESENTATION_HPP
#define EQOA_MENU_XBOX_PRESENTATION_HPP
#include "../menu_core.hpp"
namespace eqoa_menu_xbox {
inline bool same_visible_state(const eqoa_menu::MenuState& a, const eqoa_menu::MenuState& b) {
    // Elapsed time is deliberately omitted: the current renderer has no animation.
    // Compare fields rather than padding bytes. New visible state needs inclusion here.
    return a.screen == b.screen && a.selected == b.selected && a.option == b.option &&
           a.brightness == b.brightness && a.controller_connected == b.controller_connected;
}
}
#endif
