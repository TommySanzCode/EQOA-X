# Credits

## The game and its community

Sony Online Entertainment made EverQuest Online Adventures: Frontiers. The Xbox code is a fan port built from reconstruction work and community projects. The original production server and game media aren't included.

**DabDavis and contributors** published the four projects below. The links point to the revisions used for this build.

| Project | What EQOA-X uses |
| --- | --- |
| [eqoa-server](https://github.com/DabDavis/eqoa-server/tree/00ad21714794cb5a2582e9a14d8d019582bde804) | The Go world server, account and character services, and world conversion commands. The [open-db-20261219 release](https://github.com/DabDavis/eqoa-server/releases/tag/open-db-20261219) supplies the starting community world. The converter uses the [December 17 snapshot](https://github.com/DabDavis/eqoa-server/releases/tag/open-db-20261217) for equipment and route hints. |
| [eqoa-rust-client-vanilla](https://github.com/DabDavis/eqoa-rust-client-vanilla/tree/c6c60919702d37254738afdba2a127693e5da0d7) | Disc readers, packet handling, character and inventory logic, combat timing, and references for menus and player actions. The host adapts selected modules for Xbox sessions. |
| [eqoa-decomp](https://github.com/DabDavis/eqoa-decomp/tree/18509729852a03cc1f766c74729d655175a81d1d) | Reference for client behavior, including scene updates, targeting and the bank and merchant windows. |
| [eqoa-esf-tools](https://github.com/DabDavis/eqoa-esf-tools/tree/87b79805071076ba45d55834110be9533a2d4f9b) | Go readers used by the server's world converters. The local build directory is named `go-eqoa-esf-tools`. |

Each project's `NOTICE` and `LICENSE` are in the archive under `licenses/`, including the earlier MIT notices. The host integration uses AGPL-3.0-or-later. Keep the notices with the code and offer players the corresponding source for the version of the host they use, including changes and build scripts.

## Xbox, audio and video

- [XboxDev and the nxdk contributors](https://github.com/XboxDev/nxdk/tree/29638d0b001f179b73c3513489af10ddc2986216) provided the original Xbox toolchain, pbkit, sample code, audio HAL, SDL controller support and lwIP integration. The frontend includes local pbkit and audio adaptations. The source files keep their contributor notices. See `licenses/nxdk/` and `licenses/SDL/`.
- [PCSX2](https://github.com/PCSX2/pcsx2) provided the [SPU2 interpolation reference](https://github.com/PCSX2/pcsx2/tree/37a8be7b42d22960c82043ad4e394944df7b085e) and the [IPU color conversion model](https://github.com/PCSX2/pcsx2/tree/4cdda8d99ba12090bde7cfc58bb2bc410af75499). The interpolation table credits Near, nocash and Ryphecha. The adapted code uses GPL-3.0-or-later.
- [libmpeg2](https://libmpeg2.sourceforge.io/) by Aaron Holtzman, Michel Lespinasse and contributors decodes the opening movie. The local 0.5.1 code includes allocation checks. See the GPL-2.0-or-later license, authors list and change notes in the archive.
- [extract-xiso](https://github.com/XboxDev/extract-xiso), [xemu](https://github.com/xemu-project/xemu) and [FATX tools](https://github.com/mborgerson/fatx/tree/14e08b990842206d5b2ee33f82e3d284ca296b37) supported image preparation and emulator tests. [Ghidra](https://github.com/NationalSecurityAgency/ghidra) supported the original client research.

## Networking

The console uses [BearSSL](https://www.bearssl.org/) by Thomas Pornin and [Jitterentropy](https://github.com/smuellerDD/jitterentropy-library/tree/e783cf1c450bce4d72f95c9f9c84546a6094976a) by Stephan Mueller and contributors. See `xbox/fetch_network.py` for both revisions. The PC listener uses [rustls](https://github.com/rustls/rustls), [rcgen](https://github.com/rustls/rcgen), [ring](https://github.com/briansmith/ring) and [zeroize](https://github.com/RustCrypto/utils/tree/master/zeroize). Exact Rust dependencies are in `xbox/host/Cargo.lock`.

The individual components retain their own licenses. The archive includes the PCSX2 and libmpeg2 notices under `licenses/` as well as beside the earlier frontend sources. No game content is licensed through this repository.
