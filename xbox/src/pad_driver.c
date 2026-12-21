/*
 * Use the pinned nxdk driver's event-driven option for this XBE only.
 * read_pad pumps SDL on every frame, including frames before the first
 * device arrives. Keep USB debounce and hub polling in SDL's own driver.
 */
#define SDL_DISABLE_JOYSTICK_INIT_DELAY 1
#include <sdl/SDL2/src/joystick/xbox/SDL_xboxjoystick.c>
