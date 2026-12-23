# EQOA-X Converter 0.15.1

On 64-bit Windows 10 or 11, run EQOA-X-Converter.exe and select an uncompressed personal Frontiers image. This build recognizes SLUS_207.44 version 1.02. Check that 12 GiB is free. Choose a parent folder and convert. The app creates a new XboxBuild folder, refuses existing output, and leaves the disc image untouched. Wait for verification, then transfer all of XboxBuild\EQOA to the console together and launch default.xbe.

The Windows app carries its own Python runtime, Xbox compiler, SDK libraries, reader programs, and the standard server's two equipment and quest hint tables. These tables apply to the base community game. A custom world can change its rules. The original title, game media and Xbox executables are built locally from the selected image. Keep them private. Use the Notices button or --notices to extract the acknowledgements and licenses.

## Command line

The Windows subsystem app writes its progress to a log. Supply a new path for --log. Use Start-Process with -Wait -PassThru in PowerShell to obtain the exit code. A successful conversion returns zero.

~~~text
EQOA-X-Converter.exe --iso "D:\Frontiers.iso" --output "D:\XboxBuild" --log "D:\conversion.log"
EQOA-X-Converter.exe --notices "D:\Converter-notices"
~~~

## Rebuild from source

Use the prerequisites in BUILDING.md and the 64-bit CPython 3.12.10 distribution with Pillow 11.3.0 and NumPy 1.26.4. Build with MSYS2 MINGW64 Clang and LLVM 21, and the .NET Framework 4.8 system compiler. A complete offline developer cache may also be used by specifying --cache PATH --offline when preparing the kit. Use a short new build directory which does not include a personal account name.

~~~powershell
python -B xbox/converter/prepare.py C:\EQXKit
python -B xbox/converter/package.py --kit C:\EQXKit --zip C:\EQXKit\payload.zip
~~~

The preparer compiles nine stand-alone programs for disc reading and world construction, the pinned nxdk and console network libraries. It builds two table headers from the pinned community seed. The package script checks their exact hashes and includes only allowlisted runtime inputs. The finished executable is in xbox\dist\release-0.15.1. Creating the kit requires neither the game image nor a player's server data. Packaging requires the community notices in the root licenses folder. Network access is needed on a developer machine for the initial dependency fetch. The finished converter runs offline.

The Windows desktop uses the built-in .NET Framework WPF runtime. The local compiler uses LLVM, Clang, LLD and MinGW shared libraries from MSYS2. See https://packages.msys2.org/ for source packages. The Windows Python distribution includes its bundled runtime components and notices. SDK, third-party and community acknowledgements are included in the Notices folder. Additional component sources and revision pins are listed in CREDITS.md, xbox/iso_sdk.py, xbox/fetch_network.py, xbox/fetch_sources.py, xbox/server/prepare.py and xbox/host/Cargo.lock.
