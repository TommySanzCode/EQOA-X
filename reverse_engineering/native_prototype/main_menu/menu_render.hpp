#pragma once
#include <stdint.h>
#include "menu_core.hpp"
namespace eqoa_menu {
void render(const MenuState& state, uint32_t* argb, unsigned width, unsigned height);
}
