# Measuring scenery work on Xbox

Use a complete native 4:3 install and keep the host, route, time of day and camera angle consistent. The client sets its range from the visible placements on arrival and then uses completed frames to adjust it. Large scenes can start at 320, 224 or 160 units. Repeated slow frames bring the cutoff to 96. If a busy view still renders slowly for several more measurement windows, Auto can go as low as 72. The fog follows the distance and hides more of the background at the lowest setting. Short weather profiles and the underwater view retain their own distances.

## Record on a console

1. Press Start, then Back to open World Status. White toggles the meter. It starts hidden. Check that World Status shows 0.15.1. The upper meter line shows the distance mode and current range. The lower line shows the measured frame rate.
2. Leave Auto on for a first pass. Walk the ramp by Heirloom Outfitter in Freeport, approach the tower, turn around and then look toward the Permafrost cliffs around dawn. Hold the camera still for several seconds at each end. Include a second location if possible.
3. Black in World Status switches between Auto and Fixed. Fixed retains the authored distance, plus the other optimizations. Comparing both modes on one build isolates the effect of distance. Comparing releases requires the same route in each one.
4. Press X in World Status to save SESSION.TXT under EQOAFX. Copy the report before replacing it. Include the mode, distance, position, visible frame rate, time spent below 30 and any sudden scenery changes when reporting a problem.

The meter averages over roughly half a second. A 60 Hz capture can repeat frames. The recorder's output rate does not measure game FPS.

## Reproduce the desktop checks

Use a Windows PC with 64-bit Python 3.12 and the MSYS2 MinGW-w64 GCC and G++ toolchain under C:\msys64\mingw64\bin. Run from the project root with the current and previous source archives extracted separately. Point the game variable at the directory containing client.xbe and data. Set the reference to the previous *native range* client source directory. The original 0.15.0 source predates that controller.

The source archives exclude the disc-generated headers. Follow the [source build instructions](../../BUILD_FROM_ISO.md) and run the Python builder with --work pointing to a new temporary folder to keep those inputs. For example, from your current source tree run the following command with your own disc path.

~~~powershell
python -B xbox/from_iso.py 'D:\discs\Frontiers.iso' --work F:\eqx-local-inputs --output .\XboxBuild
~~~

Copy the following generated headers from the work folder into matching relative paths in each source tree. The final four are needed for the crowd replay. Keep all generated headers local. R4 and R5 below refer to development builds that preceded 0.15.1. The public 0.15.0 source predates those changes. To repeat those exact comparisons you need a local R4 tree. For a single-build check, use the current source for both paths.

- xbox/src/near_texture_ids.h
- xbox/src/cloth_bits.inc
- xbox/src/pad_icons.h
- xbox/content/ui_data.hpp
- reverse_engineering/native_prototype/main_menu/assets/menu_assets.hpp
- xbox/src/cape_art.inc
- xbox/content/wardrobe.hpp
- xbox/content/weapons.hpp
- xbox/content/worn.hpp

~~~powershell
$env:EQOAX_GAME = (Resolve-Path -LiteralPath '.\XboxBuild\EQOA').Path
$env:EQOAX_REFERENCE_SRC = (Resolve-Path -LiteralPath '..\R4\xbox\src').Path
$env:EQOAX_PROBE_WORK = Join-Path $env:TEMP ('EQX-probes-' + [guid]::NewGuid().ToString('N'))
python -B xbox/validation/performance/verify.py --depth
python -B xbox/validation/performance/workload.py
~~~

The programs copy renderer inputs to the scratch folder. Each compiler uses the matching headers for its revision. Camera positions come from converted zone bounds, terrain and dense groups of placements. Some sample points are chosen to stress visibility and may be outside walkable areas.

- **verify.py** checks frame timing, mode changes, near clipping, vertex references, sparse uploads and buffer reuse. The next pass records the second frame at each position with the authored range, 160, 96 and 72. R4 ignores a request for 72, so only the first three settings have a matched R4 reference. The summary tables use the previous client's full range as their reference column. Use workload.json for equal-distance draw comparisons.
- **--depth** adds 720 doorway, wall and street views to the 2,136 survey views at each of four settings. It compares projected opaque depth at 640 × 480 and checks group rejection against projected vertices. It cannot establish pixel equivalence for translucent layers, particles, weather or moving actors.
- **workload.py** records first-view placement selection and reads, then counts rigid triangles after clipping using host memory in place of a GPU. It measures a 104-view route and a separate 173-view sample in daylight and at night. Water, foliage, characters, texture uploads and real GPU waits are outside this triangle count. The CSV timing column describes the desktop process only.
- **obs_meter.py** requires NumPy, FFmpeg and the original calibration capture for the same 1920 × 1080, 60 Hz layout. Specify the calibration video first, then a recording and --output followed by a new report folder. The CSV has ten observations per second. Blank readings stay unscored. Recheck the crop if the capture card or screen layout changes.

## Crowds and street views

The street probes use the two source trees and environment variables above. The crowd probes also require a separate, unmodified community seed database. They open that database read-only and replay up to 47 nearby NPCs. The starting poses and camera paths are repeatable approximations. Do not point these tests at a running server profile.

~~~powershell
$env:EQOAX_NPC_SEED = (Resolve-Path -LiteralPath 'F:\offline-seed\eqoa.db').Path
python -B xbox/validation/performance/streets.py r4 96 4
python -B xbox/validation/performance/streets.py current 96 4
python -B xbox/validation/performance/city.py reference --coverage --travel
python -B xbox/validation/performance/city.py current --coverage --travel
python -B xbox/validation/performance/crowd_route.py --travel
~~~

Omit --travel on all three crowd commands to check 152 stationary views. With --travel the route has 256 moving views and 288 dense views across six worlds. The coverage check compares each hidden actor box against opaque scenery using an independent CPU depth buffer. Use it together with actual console footage to check doors, window frames, weapons and turns.

| Work counted in one replay | R4 at 96 | R5 at 96 | R5 at 72 |
| --- | ---: | ---: | ---: |
| Rigid vertices prepared, 104 route views | 761,167 | 512,568 | 393,445 |
| Rigid vertices prepared, 173 survey views | 726,168 | 597,242 | 441,287 |
| Rigid triangles, both sets combined | 881,485 | 881,485 | 646,340 |
| Actor triangles, 544 crowd views | 5,731,792 | 3,680,717 | 3,534,390 |

The last column shows a forced distance. Real Auto varies with the view. The extra visibility work costs some CPU time. Counts measure drawing work and cannot predict the FPS of a console.

## Reading Auto from a capture

Choose --seconds long enough to cover the whole video for obs_meter.py. For the same capture layout, save a crop of the distance line and run read_range.py with a time in seconds when the video clearly shows a three-digit Auto distance. In the December 22 afternoon clip that time was 31 seconds. Replace the paths and anchor for other recordings. Use a new directory for each run.

~~~powershell
python -B xbox/validation/performance/obs_meter.py "$reference" "$clip" --output "$reports" --seconds 335
ffmpeg -nostdin -v error -i "$clip" -vf 'select=not(mod(n\,6)),crop=300:64:320:760,format=gray' -fps_mode passthrough -f rawvideo "$reports/range.gray"
python -B xbox/validation/performance/read_range.py "$reference" "$reports/range.gray" "$reports" 31
~~~

## Timing the geometry work

With the same seed, game, scratch and reference paths as above, run the following steps. The reference and current commands compile the two local recorders. The compare command checks the two implementations at 96 units. The distance command compares the current one at 96 and 72. The recorder uses CPU memory for vertex uploads. Texture loading, GPU processing and network activity are outside the measurement. The values in combined.json and distance.json are in microseconds on the PC.

~~~powershell
foreach ($step in 'reference','current','compare','distance') {
    python -B xbox/validation/performance/frame_cost.py $step
    if ($LASTEXITCODE -ne 0) { throw "Check failed at $step" }
}
~~~

## Earlier comparison with R3

| Rigid scenery triangles per lighting pass | R3 at 160 | R4 at 160 | R4 at 96 |
| --- | ---: | ---: | ---: |
| Permafrost doorway | 16,955 | 11,943 | 6,850 |
| 104 views near the recorded route | 912,539 | 728,550 | 407,965 |
| 173 wider survey views | 932,016 | 803,148 | 473,520 |

The opening estimate left 1,837 of 2,136 surveyed views at their authored distance. The other 299 used 320, 224 or 160 units. At the doorway, the selected first view fell from 49,463 to 17,165 vertices and from 43 to 14 file reads. This is a replay of an approximate camera position. Extra range and screen checks have a CPU cost and some desktop passes took longer. At the authored distance, repeated-frame reads across the survey rose from 145 to 149. A 30 FPS minimum requires measurement on the original console.
