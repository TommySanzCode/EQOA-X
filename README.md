# EQOA-X

Note: This project is still in its early stages and has a long way to go. I'm actively looking for contributors to help bring EverQuest Online Adventures: Frontiers back to life. Whether you're experienced in reverse engineering, programming, or documentation, all contributions are welcome!

EverQuest Online Adventures: Frontiers on the original Xbox.

The idea is simple. Plug a controller into a 64 MB Xbox, pick a world, and meet your friends in town. One person runs the community server on a PC. Everyone else connects straight from their Xbox.

The client runs natively on the console. The goal is to keep the feel of the PS2 game.

Found a bug while building or playing EQOA-X? Have an idea for the project? Leave a comment here for quick feedback, or use one of the links below to open a separate issue we can track.

Report a bug — Tell us what happened, what you expected, and how we can reproduce it.
Ask a question — Get help with building the game, running it on Xbox or an emulator, or hosting a world.
Suggest an improvement — Describe what you’d change and how it would help.
If someone has already reported the same problem, add your details to their report. For new bugs, please open one issue per problem and include your EQOA-X version and setup if you know them.

Screenshots and short error messages are welcome. Please hide personal details, passwords, and server addresses, and keep disc images, game files, and saves private.

Thanks for testing EQOA-X and helping us bring EQOA to the original Xbox!

## Build your Xbox copy

You'll need the North American PS2 release of **Frontiers** (SLUS_207.44, version 1.02). The builder checks your disc image, extracts it locally and makes a folder you can copy straight to an original Xbox. You don't need a previous Xbox build or a running server.

1. Choose **Code > Download ZIP** and extract it once to a short path on your Windows PC, or clone this repository. Follow the [one-time setup](BUILDING.md). You'll need 64-bit Python 3.11 or newer, Git, Rust with the GNU toolchain, MSYS2 and 12 GiB of free space.
2. Double-click **Build Xbox.cmd** and pick your uncompressed PS2 ISO. Dragging the ISO onto the command file works too.
3. Wait for **Ready**. The first run downloads dependencies and builds the game. The converter draws Xbox button prompts automatically.
4. Copy **XboxBuild\EQOA** to a new game folder on your Xbox and launch **default.xbe**. Leave **client.xbe** and the subfolders beside it.

This repository contains no disc image, converted media, Xbox executables, player accounts or saved worlds. Keep your generated game folder private.

## Version 0.15.1

The Windows [converter](xbox/converter/README.md) builds from a personal Frontiers disc offline. The [server manager](xbox/manager/README.md) controls one world at a time and downloads a verified starting database on first launch. Hosts can import local terrain and combat data separately. See the [GM guide](xbox/manager/GM-TOOLS.md) and [quest revision notes](xbox/server/versions/README.md) before changing a world.

This update uses native 4:3 video and cuts down on work in crowded towns. The client skips characters hidden behind solid walls and spends less time lighting scenery outside the picture. Auto brings fog closer when frame rates stay low. You may see less distant detail in busy areas.

In the world, press **Start** and then **Back** for World Status. **White** toggles the FPS meter, which starts hidden. **Black** switches between Auto and the original view distance for this session. See [the performance checks](xbox/validation/performance/README.md) for details.

Upgrading from 0.15.0? Run the new converter with your own disc and copy the complete EQOA folder into a new directory on your Xbox. On the host, back up the profile and stop the old server before opening the new manager.

The desktop programs use separate build instructions. The source build steps above are for developers who want to build the game directly.

## Where to start

| If you're working on… | Start here |
| --- | --- |
| Boot sequence, title screen and sound | `xbox/boot/`, `xbox/boot_build.py` and `reverse_engineering/native_prototype/frontend_iteration9b/` |
| World rendering, controls and the HUD | `xbox/src/` and `xbox/input/` |
| The link between the Xbox and the host | `xbox/src/session.cpp`, `xbox/PROTOCOL.md` and `xbox/host/src/bin/session.rs` |
| World integration and server tools | `xbox/server/`, `xbox/host/` and `xbox/community.py` |
| Animation, movement and disc formats | `src/`, `include/`, `tools/` and `reverse_engineering/tools/` |
| Tests and controller replays | `tests/` and `xbox/validation/` |

For a small example that crosses the whole project, follow a sale from `xbox/src/counter.inc` to `xbox/host/src/commerce.rs`. The controller checks are in `xbox/validation/check_counter_0_14_10.py`.

## Building the PC host

Start in the project root on Windows. You'll need Python 3.11 or newer, a current Rust toolchain with edition 2024 support, MinGW-w64 and Go on your PATH. The Windows build used the GNU Rust target and Go 1.27.5.

```powershell
python -B xbox/fetch_sources.py
python -B xbox/server/prepare.py --fetch --sources
python -B xbox/community.py
```

The first two commands fetch the pinned community projects, world seed and Windows Go tools. The last one builds the host in `xbox/dist/PC/`. Read `xbox/HOSTING.md` before running `Start-Server.cmd`. Keep a fresh build separate from a live world and back up saves before updating. The host can also build additional world tables from your disc image. See `xbox/server/BUILD.md`.

## Thanks

A lot of this work starts with **DabDavis and the EQOA community**. The [server](https://github.com/DabDavis/eqoa-server) and its community world give players somewhere to meet. The [Rust client](https://github.com/DabDavis/eqoa-rust-client-vanilla), [decompilation project](https://github.com/DabDavis/eqoa-decomp) and [ESF tools](https://github.com/DabDavis/eqoa-esf-tools) helped bring the disc formats, menus and combat behavior over to Xbox.

Thanks to [XboxDev](https://github.com/XboxDev/nxdk) for the homebrew toolchain and to the people who kept EQOA alive by documenting the game and rebuilding its world. The [credits page](CREDITS.md) lists the projects, what each one contributed and where to find their license notices.

EQOA-X is an unofficial fan project. The original game and its artwork belong to their respective owners.
