# Build EQOA-X from your own disc

The Windows builder creates a folder you can transfer to an original Xbox with 64 MB of RAM and a dashboard that can launch homebrew. It builds the Xbox client. The PC host is a separate program and only the person hosting a world needs to run it.

## What you need

- Your own uncompressed North American **EverQuest Online Adventures: Frontiers** PS2 ISO. The supported release is SLUS_207.44, version 1.02. The original EQOA disc, other revisions and modified images aren't interchangeable.
- A 64-bit Windows PC, 12 GiB free for the build and an internet connection on the first run.
- [Python for Windows](https://www.python.org/downloads/windows/) 3.11 or newer with pip and the file picker. The build was tested with 64-bit Python 3.12.
- [Git for Windows](https://git-scm.com/download/win) and [Rust via rustup](https://rustup.rs/). Make both available in a new terminal. Install the GNU toolchain below. You can keep your usual Rust default.
- [MSYS2](https://www.msys2.org/) in `C:\msys64`. Install the MINGW64 packages listed below.

In PowerShell, install the Rust toolchain once.

```powershell
rustup toolchain install stable-x86_64-pc-windows-gnu
```

In the **MSYS2 MINGW64** terminal, run this once.

```sh
pacman -S --needed make bash findutils grep sed coreutils mingw-w64-x86_64-gcc mingw-w64-x86_64-clang mingw-w64-x86_64-llvm-tools mingw-w64-x86_64-lld
```

## Build and play

1. On GitHub, choose **Code > Download ZIP** and extract it once to a short path such as `C:\EQOAX`. Open the folder that contains **Build Xbox.cmd**. If you cloned the repository, open the clone directly.
2. Double-click **Build Xbox.cmd**, then select your PS2 ISO. You can also drop the ISO onto the command file.
3. Leave the window open until it says **Ready**. The first run downloads and compiles dependencies. The console shows eight stages. The SDK build and the first world conversion can take several minutes.
4. Copy the complete `XboxBuild\EQOA` folder to a new folder on your Xbox. Keep the directory layout intact. Start **default.xbe**. The title screen launches **client.xbe** for the world.
5. Select a community server or the PC host on your network. The ISO and build tools stay on the PC. Your Xbox connects to the host directly.

Use a fresh output folder each time. The builder refuses to replace an existing one. Keep private builds, disc images and converted media off GitHub.

## How it works

The builder opens the image read-only and checks its size and SHA-256 before fetching project dependencies. For this release the size is 3,056,369,664 bytes and the SHA-256 is `87a3924901f18ff9cdef6846177d35292e73377e88b05a9b7a872272c5192d2b`. Renaming the file is fine. A different digest stops the build.

It reads the files from the ISO locally. The network downloads provide the pinned Xbox SDK, networking libraries, community Rust readers, Go server source and public world seed. Rust also fetches crates from the lockfile. If needed, pip installs Pillow into the temporary build folder. The converter does not send the ISO, game content, accounts or save files to these services.

The inputs listed in `xbox/conversion/inputs.txt` set up a fresh working directory. The scripts reconstruct startup graphics and audio, the six original worlds, twelve community worlds, the portrait area, maps, foliage, models and UI. Numeric bindings in `xbox/conversion/` specify menu navigation, sprite rectangles, camera settings and word IDs. Text and pixels come from your disc. Starting equipment and skill hints use the verified community seed. This path needs no previous game build, private research tree, running server or PS2 emulator.

The default controller icons are drawn locally. You can supply a custom set using `--buttons`. See `xbox/tools/pack_pad_icons.py` for the 19 PNG names. The Xbox build omits the two PS2 memory-card browser icons. It keeps the Xbox save directory and settings logic.

The result contains two Xbox executables, 207 files in `data`, one movie and 107 music streams. The transfer step checks all 317 files. A separate `SHA256SUMS.txt` records the actual output. Build timestamps and your choice of button art can change the executable hashes.

## Command line

Run from the extracted source directory in PowerShell. Check the tools and optionally verify an image without downloading or compiling anything.

```powershell
python -B xbox/from_iso.py --check
python -B xbox/from_iso.py --check "D:\Games\Frontiers.iso"
```

Choose a new output folder and optionally keep the intermediate files in a separate, new directory.

```powershell
python -B xbox/from_iso.py "D:\Games\Frontiers.iso" --output D:\XboxBuild --work D:\EQOAWork
```

For a repeat offline build, keep the first working directory and use it as a trusted dependency cache. Cargo's package cache, Pillow and NumPy must also be available. The standalone converter includes the image and array libraries. The build still reads and verifies the ISO again.

```powershell
python -B xbox/from_iso.py "D:\Games\Frontiers.iso" --offline --cache-root D:\EQOAWork --output D:\XboxBuild2
```

## If the build stops

- **Disc mismatch** means the revision, size or SHA-256 differs. Use a complete, unmodified image. An archive such as a 7z file needs extracting first.
- **Command not found** usually means you need a new terminal after installing a prerequisite. Check the GNU Rust toolchain and MSYS2 package list above.
- **Long path or compiler path errors** can occur in deeply nested folders. Move the extracted source near the drive root and supply a short `--work` path without spaces.
- **Network or checksum failure** stops the build. Retry with a working connection and a new work folder. The pinned versions matter.
- **Compiler failure** is easier to diagnose with `--work`. Check `xbox/build/sdk.log`, `boot.log` and `build.log` inside the retained work folder. Private paths and converted game files may be present. Share only the relevant error text.

For PC hosting instructions see the source README, `xbox/server/BUILD.md` and `xbox/HOSTING.md`.

## Television output

Both Xbox programs request native 640 by 480 for a 4:3 television. The original 448-line game picture is centered at full width. The console and cable choose the supported scan mode. A capture device can still stretch the signal. Set its display aspect to 4:3 if circles look wide. The converter leaves the Xbox dashboard alone.

## Optional controls on compatible community worlds

Hold Back for Quick Chat, then hold a direction to edit a choice. Black opens the ability bar picker. Use Left or Right to switch between the two bars, Up or Down to pick a slot and A to set the shortcut. Assign the same action to the same slot to remove it. Y uses the selected shortcut once. A memorized spell takes its slot back. The shortcut is a separate local copy for that character. Start in the Quick Chat editor still saves the actual menu entry to the server.

Host rules can disable shortcuts and Auto-Cast. A rotation uses up to three chosen abilities and needs an explicit attack on a creature. It starts off every visit. The Xbox never chooses your next enemy.

In Xbox options, open Colors, then Map, to enable nearby service markers. The map can show mixed spell vendors and filter class-specific shops. Quest data follows host settings. In Sound Options, X opens the optional disc music player. The regular game music remains the default.

## Optional community arena media

Icetomb is a community addition. Nothing extra is needed for the standard disc worlds. If you already have the supported community music cache, run this from the source root using Python 3.12. Film conversion also needs Pillow with DDS DXT1 support, tested with version 11.3.0. Choose a new output folder.

```powershell
python -B xbox/tools/arena_media.py "D:\Community\music" "D:\XboxExtras"
```

The tool checks the size and SHA-256 of `xmasboss.bgm` and `icetomb-end-v3.bgm` when present. Copy just the resulting `ice.bgm` or `ice.fmv` files from the staged `data` folder into your existing game's `data` folder. Keep all converted disc files. These additions require a compatible host. They are optional, stay on your own hardware and can be omitted independently. Playback has been checked with synthetic media. The community originals still need a hardware check.

## Windows applications

See the [offline converter](xbox/converter/README.md) and [server manager](xbox/manager/README.md) for developer builds.
