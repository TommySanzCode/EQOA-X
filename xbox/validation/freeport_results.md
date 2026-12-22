# Town scenery replay

Run `python -B xbox/validation/check_freeport.py` from the project root.
This run used Python 3.12, GCC and G++ from `C:/msys64/mingw64/bin`, the
local offline conversion at `xbox/dist/iso-builds/0.14.10-offline/EQOA`
and the original `xbox/dist/source-releases/0.14.10/github-source/xbox/src`.
Use `--game` and `--baseline` for equivalent local paths. The baseline
`region.cpp` SHA-256 starts with `FE08EE60238E6CCD` and
`scenery_groups.inc` starts with `00F7BFBFD8930B12`.

Each route drives 500 synthetic cameras through converted world 0. Counts
describe work in a PC replay, with the real scenery batching code and
simulated GPU buffers. Draws here count static scenery placements before
material grouping. Spill frames use the second vertex bank.

| Route | Scenery draws | Vertex references | Vertices copied | Spill frames |
| --- | ---: | ---: | ---: | ---: |
| Freeport street, before | 75,661 | 49,425,213 | 8,503,059 | 102 |
| Freeport street, after | 57,709 | 42,430,365 | 6,190,253 | 30 |
| Freeport doorway, before | 85,230 | 56,076,255 | 9,627,030 | 62 |
| Freeport doorway, after | 73,188 | 50,763,057 | 7,726,527 | 23 |
| Halas, both | 63,703 | 30,992,952 | 5,454,482 | 0 |

The CPU depth check at 640 × 480 found no omitted triangle closer than
retained opaque geometry in 522,254 covered street samples and 1,125,523
doorway samples. The doorway trace dropped 12,043 prior draws and added
one. Over 628 doorway frames including the range stress sweep, the separate
occlusion probe classified 5,171 of 60,288 synthetic actor boxes as hidden,
up from 5,168. Check characters near entrances on hardware.

With identical input draws, both batchers matched all 1,500 per-frame
digests for material state and ordered vertices in each screen tile.
Halas tile writes fell from 2,421,246 to 727,831. Its full ordered
scenery, effects, volumes, sounds and probe records matched.

The depth check samples CPU triangles. It excludes deferred passes and
uses only opaque, unlayered surfaces as cover. These checks cannot
establish GPU timing, hardware FPS or visual parity outside these views.
