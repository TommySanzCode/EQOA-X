# Build the Frontiers Xbox host

This source package contains the multiplayer components of an original Xbox client port. It does not include the console game. See HOSTING.md for configuration and PLAYING.md in the player package for the controller flow.

## Windows or Linux

Install Python 3.11 or later, a current stable Rust toolchain supporting edition 2024 and the committed Cargo.lock, the platform's native C build tools for ring, and Go 1.27.5. Use a normal writable build directory. On Windows this project used the x86_64-pc-windows-gnu Rust toolchain with MinGW-w64 on PATH. Linux requires a native Rust toolchain, GCC and the development libraries of the host distribution. The Windows versions were compiled in the preservation workspace. The standalone instructions and Linux build are untested.

For the EQOA-X source archive, prepare the dependencies as described in the root README first. Then run this from the xbox directory. For the standalone host bundle run it from the folder containing community.py.

~~~sh
python -B community.py
~~~

This compiles the world and console listener and stages them in dist/PC. The first build downloads the Go modules, Rust packages and pinned public database. No central service is required to host a game. For an offline build, cache the dependencies and put the pinned compressed database in server/local first, then add --offline.

To include optional ground, water, weather, body reach and attack timing tables, supply your own image to a **fresh** output folder.

~~~sh
python -B community.py --iso "/path/to/Frontiers.iso" --out "dist/MyWorld"
~~~

The two upstream data converters read your local image. They write the derived tables only under that output folder. Do not commit the image, generated data or the server's save files. Preserve the seed separately from live saves. The public seed version, URL and digest are in server/prepare.py. Building the server does not launch it.

## Working on the source

* server/local/eqoa-server contains the pinned upstream game, account and database source, embedded upstream resources and world conversion tools used by this build. Its local Go module dependency lives in server/local/go-eqoa-esf-tools.
* server/build_world.py creates a Go source overlay at build time. The files under server/bridge add the database lock, initial seed and console listener lifetime. On Windows the overlay also adapts the filesystem query. Keep the upstream main function insertion points in sync when updating the server.
* host/src/bin/session.rs owns a game session for each console. Its supporting modules cover TLS, listener capacity, combat, social actions and commerce. The Rust libraries needed by that binary live in references/eqoa-rust-client-vanilla. The source bundle selects those libraries and the game modules used by host/build.rs and the listener. It omits development-only dependencies and preserves the locked application dependencies.
* PROTOCOL.md records the Xbox link. When changing wire layouts, coordinate the console and host versions. SOURCES.md records upstream references and license notices.

The new host integration is under AGPL-3.0-or-later. Keep the notices and corresponding source with server changes and make the source of the version you operate available to players. Game content remains separate. No public hosting, publication or outside review is implied by this archive.
