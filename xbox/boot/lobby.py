"""Supply the Xbox-only server screens with the original SETUP animation."""
from pathlib import Path
import re

# The two background halves, four animation atlases and the island.
SHEETS=((0xb42188d3,512),(0xafa5d446,512),(0x7203c226,128),
        (0x83917877,128),(0x951f2ec8,128),(0xa6ace519,128),(0xf0e0b4dd,64))


def inputs(native):
    front=native/'frontend_iteration9b'
    assets=native/'front_end_fidelity'
    yield front/'assets/assets.hpp'
    for file in ('gs_math.cpp','gs_math.hpp','renderer_fast.hpp','render_profile.hpp'):
        yield front/'native'/file
    for name in ('title_animation.hpp','title_rng.hpp','title_animation_tables.hpp','title_animation.cpp'):
        yield assets/'native'/name


def sources(native):
    yield Path(__file__).resolve()
    front=native/'frontend_iteration9b/native'
    yield front/'renderer.hpp'
    yield front/'renderer.cpp'
    for resource,_ in SHEETS:
        for suffix in ('i8','palette.rgba'):
            yield native/'front_end_fidelity/assets/setup'/f'texture_{resource:08x}.{suffix}'


def stage(work,native):
    front=native/'frontend_iteration9b/native'
    # Keep the same blitter and GS math in both XBEs. No second copy of
    # the complete frontend asset bank or font subsystem is linked here.
    header=(front/'renderer.hpp').read_text().replace('../assets/assets.hpp','assets.hpp')
    (work/'renderer.hpp').write_text(header)
    text=(front/'renderer.cpp').read_text()
    text=text[:text.index('void Renderer::ui(')]+'}\n'
    text=text.replace('#include "startup_textures.hpp"','')
    text=text.replace('if(!t)t=assets::startup_texture(hash);','')
    (work/'scene_blit.cpp').write_text(text)
    used={int(h,16) for h in re.findall(r'c\.draw\(0x([a-f0-9]+)u', (work/'title_animation.cpp').read_text())}
    if not used.issubset({x[0] for x in SHEETS}):raise ValueError('Unexpected SETUP texture')
    bank=bytearray()
    entries=[]
    for key,side in SHEETS:
        directory=native/'front_end_fidelity/assets/setup'
        pixels=(directory/f'texture_{key:08x}.i8').read_bytes()
        palette=(directory/f'texture_{key:08x}.palette.rgba').read_bytes()
        if len(pixels)!=side**2 or len(palette)!=1024:raise ValueError(f'Bad title texture {key:x}')
        entries.append(f'{{0x{key:08x}u,{side},{len(bank)}}}')
        bank.extend(pixels)
        bank.extend(palette)
    (work/'scene_sheets.inc').write_text('constexpr Sheet sheets[]={'+','.join(entries)+'};\n'
                                          f'constexpr unsigned bank_size={len(bank)};\n')
    return bank
