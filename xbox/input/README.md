# Xbox analog controls

The live game uses [eqoa_pad.h](eqoa_pad.h) through [walk_bridge.cpp](../src/walk_bridge.cpp). The adapter is new, SDK-independent C code. It translates two signed 16-bit sticks to the four unsigned inputs expected by the existing local reconstruction. Each goes through the client's `VIPad::ScaleStick` reconstruction exactly once.

| Physical control | Intent before scaling | Mode 3 action |
| --- | --- | --- |
| Left stick up | Forward = −SDL Y | Move along the horizontal camera view |
| Left stick right | Side = +SDL X | Move right relative to that view |
| Right stick right | Orbit = −SDL X | Call `OrbitRight(-orbit)` with the default inversion setting |
| Right stick up | Pitch = +SDL Y | Call `OrbitIn(-pitch)` on land. The underlying client routes this to `SwimUp(-pitch)` in liquid |
| Hold B | Walk only | Suppress running on the left stick |

`eqoa_pad_map_sdl` accepts SDL axes with positive Y down. For native XID reports with positive Y up, `eqoa_pad_map` complements Y once before forwarding. The vendored nxdk [Xbox joystick driver](../../reverse_engineering/vendor/nxdk/lib/sdl/SDL2/src/joystick/xbox/SDL_xboxjoystick.c#L447-L461) complements both Y axes, and [SDL's controller mapping](../../reverse_engineering/vendor/nxdk/lib/sdl/SDL2/src/joystick/SDL_gamecontroller.c#L1040) uses axes 1 and 4 unchanged. The old zone walk demo's direct Y mapping is a different convention.

## Evidence and port decisions

* CLIENT `0x0040F168` reads RX, RY, LX and LY at offsets `+0x7194` through `+0x71A0`. The no-keyboard path negates RX and LY. The Xbox adapter folds the signs into the routed bytes before scaling. See the community [axis handling](https://github.com/DabDavis/eqoa-decomp/blob/18509729852a03cc1f766c74729d655175a81d1d/modules/client/src/viclient.cpp#L2325-L2351) and [mode 3 dispatch](https://github.com/DabDavis/eqoa-decomp/blob/18509729852a03cc1f766c74729d655175a81d1d/modules/client/src/viclient.cpp#L2614-L2632) alongside the local [input path](../../reverse_engineering/native_prototype/player_input/input.hpp).
* The original `VIPad::ScaleStick` at linked address `0x008BE4E8` produces zero for bytes 88 through 167, then advances in steps of 1/88 towards ±1. See the community [C++ reconstruction](https://github.com/DabDavis/eqoa-decomp/blob/18509729852a03cc1f766c74729d655175a81d1d/src/vipad.cpp#L134-L150) and [Rust implementation](https://github.com/DabDavis/eqoa-rust-client-vanilla/blob/c6c60919702d37254738afdba2a127693e5da0d7/crates/vi/src/pad.rs#L107-L118).
* The adapter uses a circular 30% drift guard and 1.33× axis gain, based on the native host settings in [the community client](https://github.com/DabDavis/eqoa-rust-client-vanilla/blob/c6c60919702d37254738afdba2a127693e5da0d7/crates/eqoa/src/input.rs#L112-L169). Both are Xbox tuning choices. Integer arithmetic rounds to the nearest byte and saturates at 0 and 255. The code retains the original frame-by-frame run threshold. No run hysteresis is applied.
* In [camera-relative movement](../../reverse_engineering/native_prototype/view_relative/relative.hpp), a scaled magnitude above 0.01 moves the walker. Above 0.70, running is allowed unless walking is forced or movement flags mask it. The direction is normalized, including diagonals.
* Mode 3 and the B shortcut are port choices. The recovered camera initializer defaults to mode 0. The port uses the local reconstruction's initial walking and running parameters of 3 and about 8.8333 before damping, with a 32 ms integration step and a 200 ms elapsed-time cap. Initial camera pitch is about 30°, radial limits are 1.5–25, and the angular and radial rate parameters are π/2 and 11.75 before damping. See `init_parms`, `initial` and `camera_gains` in the [bridge](../src/walk_bridge.cpp). These are initialization parameters, not measurements of the live controller's speed.

## Verification

Run `python -B xbox/input/test_pad.py` from the project root on the prepared Windows workspace. It uses the local analysis database and player-input oracle, Python 3, MinGW-w64 G++ in `C:/msys64/mingw64/bin`, MSYS2 Bash and the vendored nxdk. The temporary binaries are removed on exit.

The test checks six linked CLIENT instructions, 262,144 combinations of signed axes against a separate double-precision model, raw XID and SDL equivalence, ten camera-relative gait and direction cases, and all 256 scaled float words against the original EE instruction oracle. It also compiles the header as C11 for 32-bit Xbox x86. The gait fixture uses distinct synthetic gains to identify each branch. The checks cover the adapter and ordinary camera-relative movement. They do not exercise camera collisions, swimming, a physical gamepad or live console execution.
