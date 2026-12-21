# Source and asset provenance

This local build adapts the owner's PS2 Frontiers image and the reconstruction in this workspace. The disc supplies the movies, sound, textures, models, animations, world geometry, interface layouts and strings. Original files stay in the preservation tree. The Xbox copies use converted runtime formats. The disc and converted game content are private. Keep them out of public releases.

## Pinned community sources

The movie prefetch queue and scheduler, 24-bit depth setup, frame cache, vertex sharing and emulator checks are new Xbox implementations in this workspace. The PS2 image supplies the movie and original sound and picture assets. The character preview uses the starting values and camera conventions in the locally pinned client. See BUILDING.md in the source archive for the disc conversion and compiler setup.

* [DabDavis and contributors, EQOA Rust client](https://github.com/DabDavis/eqoa-rust-client-vanilla/tree/c6c60919702d37254738afdba2a127693e5da0d7). The community host links the ESF, VI, EE, network and DRDP crates and adapts the character, inventory, action and encounter code. The Xbox converters use the disc readers. See the client notice and GNU AGPL in the PC folder.
* [DabDavis and contributors, EQOA server](https://github.com/DabDavis/eqoa-server/tree/9f56aa7275fc20b4d9b4368b54d68e0cc33ec79d). The Windows build uses the Go server and [community world snapshot](https://github.com/DabDavis/eqoa-server/releases/tag/open-db-20261217). Server LICENSE and NOTICE accompany the PC files. The community world is an independent recreation.
* [EQOA decompilation](https://github.com/DabDavis/eqoa-decomp/tree/18509729852a03cc1f766c74729d655175a81d1d). Reference for recovered behavior. Its license is under licenses/eqoa-decomp in the source archive.
* [Go ESF tools](https://github.com/DabDavis/eqoa-esf-tools/tree/87b79805071076ba45d55834110be9533a2d4f9b). Server data conversion uses this pinned dependency. The exact source URLs, toolchain versions and digests are recorded in xbox/server/prepare.py and xbox/fetch_sources.py.

## Networking

* The original Xbox implementation uses [BearSSL](https://www.bearssl.org/) and [Jitterentropy](https://github.com/smuellerDD/jitterentropy-library). The pinned builds are in xbox/fetch_network.py and xbox/network/build.py. These libraries are linked into the Xbox application.
* The operator-side application uses [rustls](https://github.com/rustls/rustls), [rcgen](https://github.com/rustls/rcgen), ring and zeroize. See host/Cargo.lock for exact package versions. The upstream Go modules are listed in the server go.mod and go.sum files.
* The Xbox network protocol and controller screens are new integration work. The community host uses loopback sessions to the upstream game service. The standalone source package includes the server and its two conversion tools, the required Go module sources, and only the Rust client libraries and modules needed by the console listener. The Rust workspace manifests in that package omit unused development dependencies.

## Implementation boundaries

* The files in xbox/src, xbox/boot and xbox/host describe newly written Xbox and Windows integration. They are not recovered Sony source files. The Rust package in xbox/host uses AGPL-3.0-or-later. Keep the corresponding source, modifications, build scripts and all upstream notices together.
* The existing native prototype supplies the title sequence, menu, sound, room and movement math. The C animation, playback and skinning implementations in the preservation project are reconstructions. See the original findings for evidence and unresolved behavior.
* The native target uses the workspace copy of [nxdk](https://github.com/XboxDev/nxdk) with pbkit, SDL and lwIP. Build and image tools remain in the earlier project tree. Consult their individual license files and the upstream notices for embedded third-party code. The Xbox image is made with extract-xiso.
* The Xbox build stages a temporary copy of frontend_iteration9b. Its decoded setup sheets, recovered sound banks, title sequencer and original disc movie supply the startup presentation. The Xbox code adds scheduling, menus, controller handling, music transfer and the GPU overlay. The character layout follows the referenced client’s pregame stage and selection code, adapted to Xbox controls. This workspace contains no original Sony server.
* The Xbox executable uses the pinned nxdk SDL Xbox joystick driver with SDL_DISABLE_JOYSTICK_INIT_DELAY. The program polls new devices while drawing. The default AC97 build consumes analog stereo. The developer-only --dual mode requires a second working output and is unverified.

## ISO builder

The standalone builder draws simple Xbox controller symbols locally with Pillow. The optional custom PNG set remains a separate user input. Menu links, sprite coordinates, appearance ranges, camera settings and world-name IDs are described in xbox/conversion. Game pictures, text, geometry and music are read locally from the supported image. Only the Xbox version omits the PlayStation 2 memory-card browser icon writes.
