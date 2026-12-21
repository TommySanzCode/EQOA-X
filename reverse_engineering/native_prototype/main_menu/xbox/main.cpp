#include <hal/video.h>
#include <windows.h>
#include <SDL.h>
#include <stdint.h>
#include <string.h>
#include "../menu_core.hpp"
#include "../menu_render.hpp"
#include "controls.hpp"
#include "presentation.hpp"

namespace {
constexpr unsigned kWidth = 640, kHeight = 480;
// Static storage avoids placing a 1.2 MB image on the target thread stack.
alignas(16) uint32_t frame[kWidth * kHeight];

uint32_t held_buttons(SDL_GameController* pad) {
    if (!pad) return 0;
    using namespace eqoa_menu_xbox;
    uint32_t bits = 0;
    if (SDL_GameControllerGetButton(pad, SDL_CONTROLLER_BUTTON_DPAD_UP)) bits |= Up;
    if (SDL_GameControllerGetButton(pad, SDL_CONTROLLER_BUTTON_DPAD_DOWN)) bits |= Down;
    if (SDL_GameControllerGetButton(pad, SDL_CONTROLLER_BUTTON_DPAD_LEFT)) bits |= Left;
    if (SDL_GameControllerGetButton(pad, SDL_CONTROLLER_BUTTON_DPAD_RIGHT)) bits |= Right;
    if (SDL_GameControllerGetButton(pad, SDL_CONTROLLER_BUTTON_A)) bits |= Confirm;
    if (SDL_GameControllerGetButton(pad, SDL_CONTROLLER_BUTTON_B)) bits |= Back;
    if (SDL_GameControllerGetButton(pad, SDL_CONTROLLER_BUTTON_START)) bits |= Start;
    return bits;
}

SDL_GameController* open_first_controller() {
    const int count = SDL_NumJoysticks();
    for (int i = 0; i < count; ++i) {
        if (!SDL_IsGameController(i)) continue;
        SDL_GameController* pad = SDL_GameControllerOpen(i);
        if (pad) {
            DbgPrint("MENU1 controller connected: %s\n", SDL_GameControllerName(pad));
            return pad;
        }
    }
    return nullptr;
}
}

int main() {
    if (!XVideoSetMode(kWidth, kHeight, 32, REFRESH_DEFAULT)) {
        DbgPrint("MENU1-20260911-A: XVideoSetMode failed\n");
        return 1;
    }
    unsigned char* const display = XVideoGetFB();
    if (!display) {
        DbgPrint("MENU1-20260911-A: no framebuffer\n");
        return 1;
    }
    // Debug output goes to the kernel debugger, not over the authored menu.
    DbgPrint("FRONTIERS MENU PROTOTYPE / MENU1-20260911-A\n");
    const bool sdl_ready = SDL_Init(SDL_INIT_GAMECONTROLLER | SDL_INIT_TIMER) == 0;
    if (!sdl_ready) DbgPrint("MENU1 SDL controller initialization failed: %s\n", SDL_GetError());
    SDL_GameController* pad = sdl_ready ? open_first_controller() : nullptr;
    eqoa_menu::MenuState state{};
    eqoa_menu::MenuState last_presented{};
    bool has_frame = false;
    eqoa_menu_xbox::Controls controls{};
    DWORD previous_tick = GetTickCount();
    DWORD next_scan = previous_tick;
    bool quit = false;
    while (!quit) {
        bool detached_this_frame = false;
        if (sdl_ready) {
            SDL_Event event;
            while (SDL_PollEvent(&event)) {
                if (event.type == SDL_QUIT) quit = true;
                if (event.type == SDL_CONTROLLERDEVICEREMOVED && pad &&
                    pad == SDL_GameControllerFromInstanceID(event.cdevice.which)) {
                    SDL_GameControllerClose(pad);
                    pad = nullptr;
                    detached_this_frame = true;
                }
            }
            SDL_GameControllerUpdate();
            if (pad && !SDL_GameControllerGetAttached(pad)) {
                SDL_GameControllerClose(pad);
                pad = nullptr;
                detached_this_frame = true;
            }
        }
        const DWORD now = GetTickCount();
        // A disconnect is delivered before adopting another controller. This
        // resets repeat/edge state even when two controllers swap in one frame.
        if (sdl_ready && !pad && !detached_this_frame &&
            static_cast<int32_t>(now - next_scan) >= 0) {
            pad = open_first_controller();
            next_scan = now + 500u;
        }
        const float dt = static_cast<float>(now - previous_tick) * 0.001f;
        previous_tick = now;
        const eqoa_menu::InputFrame input = controls.sample(held_buttons(pad), pad != nullptr, dt);
        eqoa_menu::update(state, input);
        const bool dirty = !has_frame || !eqoa_menu_xbox::same_visible_state(state, last_presented);
        if (dirty) eqoa_menu::render(state, frame, kWidth, kHeight);
        XVideoWaitForVBlank();
        if (dirty) {
            memcpy(display, frame, sizeof(frame));
            XVideoFlushFB();
            last_presented = state;
            has_frame = true;
        }
        // Also prevents busy spinning if the HAL cannot install its vblank ISR.
        Sleep(1);
    }
    if (pad) SDL_GameControllerClose(pad);
    if (sdl_ready) SDL_Quit();
    return 0;
}
