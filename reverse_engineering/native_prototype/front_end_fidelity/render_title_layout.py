"""Inspect native layout commands with original pixels; not a PS2 GS renderer.

This draws an application preview from its source assets and native command
trace. No generated/repainted artwork, video screenshots, enhancement, scaling,
or replacement font is used. Ordinary host source-over is an explicit display
approximation until the original GPU blend/sampling path is implemented.
"""
import hashlib
import json
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    trace_path = HERE / 'host_layout/title_layout_trace.json'
    metrics_path = HERE / 'assets/arialui/arialui_fidelity_metrics.json'
    trace = json.loads(trace_path.read_text())
    metrics = json.loads(metrics_path.read_text())
    atlas_path = HERE / 'assets/arialui/arialui_ascii_atlas.png'
    atlas = Image.open(atlas_path).convert('RGBA')
    glyphs = {g['code_unit']: g for g in metrics['glyphs']}
    paths = [Path(__file__).resolve(), trace_path, metrics_path, atlas_path]
    base = Image.new('RGBA', (640, 448), (0, 0, 0, 255))
    for dx, resource in [(0, 'b42188d3'), (320, 'afa5d446')]:
        path = HERE / f'assets/setup/texture_{resource}_mip0.png'
        paths.append(path)
        source = Image.open(path).convert('RGBA')
        assert source.size == (512, 512)
        base.paste(source.crop((0, 0, 320, 448)), (dx, 0))
    arrows = {}
    for ui_id in [0x58, 0x59]:
        path = HERE / f'assets/ui/arrow_{ui_id:02x}.png'
        paths.append(path)
        arrows[ui_id] = Image.open(path).convert('RGBA')

    def blit_text(frame, command, dx, dy, color):
        x = command['x'] + dx
        y = command['y'] + dy
        start = x
        for char in command['text']:
            g = glyphs[ord(char)]
            r = g['atlas_rect']
            patch = atlas.crop((r['x'], r['y'], r['x'] + r['width'], r['y'] + r['height']))
            ink = Image.new('RGBA', patch.size, tuple(color))
            ink.putalpha(patch.getchannel('A'))
            frame.alpha_composite(ink, (x, y))
            x += g['draw_advance']
        assert x - start == command['width']

    def blit_arrow(frame, command):
        patch = arrows[command['ui_texture_id']].copy()
        assert patch.size == (command['width'], command['height'])
        alpha = command['alpha']
        patch.putalpha(patch.getchannel('A').point(lambda a: round(a * alpha)))
        frame.alpha_composite(patch, (command['x'], command['y']))

    textures = {}
    def blit_animation(frame, command):
        resource = command['resourceHash']
        if resource not in textures:
            path = HERE / f'assets/setup/texture_{resource:08x}_mip0.png'
            paths.append(path)
            textures[resource] = Image.open(path).convert('RGBA')
        source = textures[resource]
        x, y, w, h = (command[k] for k in ['srcX', 'srcY', 'width', 'height'])
        assert 0 <= x < x + w <= source.width and 0 <= y < y + h <= source.height
        assert command['blend'] == 3 and 0 <= command['alpha'] <= 1
        assert command['flags'] & ~7 == 0
        patch = source.crop((x, y, x + w, y + h))
        if command['flags'] & 1:
            patch = patch.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if command['flags'] & 2:
            patch = patch.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        patch.putalpha(patch.getchannel('A').point(lambda a: round(a * command['alpha'])))
        # Explicit host inspection approximation: nearest integer destination.
        # The native command retains the original float for a real GPU backend.
        frame.alpha_composite(patch, (round(command['dstX']), round(command['dstY'])))

    out = HERE / 'previews'
    out.mkdir(exist_ok=True)
    frames = []
    scenarios = []
    for case in trace['cases']:
        name = ['play', 'network', 'options'][case['selected']]
        scenarios.append((f'title_layout_{name}.png', case, [], None))
    animation_path = HERE / 'native/animation_trace.json'
    if animation_path.exists():
        animation = json.loads(animation_path.read_text())
        paths.append(animation_path)
        for frame_trace in animation['frames']:
            call = frame_trace['call']
            scenarios.append((f'title_animation_call_{call:03d}.png', trace['cases'][0],
                              frame_trace['commands'], call))
    for filename, case, commands, animation_call in scenarios:
        frame = base.copy()
        for command in commands:
            blit_animation(frame, command)
        for i, label in enumerate(case['labels']):
            if i == case['selected']:
                blit_arrow(frame, case['arrows'][0])
            blit_text(frame, label, *label['shadow'], [0, 0, 0, 255])
            blit_text(frame, label, 0, 0, label['rgba'])
            if i == case['selected']:
                blit_arrow(frame, case['arrows'][1])
        path = out / filename
        frame.convert('RGB').save(path)
        frames.append({'path': str(path.relative_to(HERE)), 'sha256': sha(path),
                       'size': [640, 448], 'selected': case['selected'],
                       'animation_call': animation_call})
    report = {'scope': 'Title layout and sampled animation command inspection from native C++ and original pixels.',
              'inputs': {str(p.relative_to(HERE)): sha(p) for p in paths},
              'frames': frames,
              'not_implemented_in_this_preview': ['real-time animation cadence', 'music', 'intro', 'options pages',
                                                 'GS blend/filter/dither/interlace/display aspect'],
              'host_compositor': 'RGBA source-over; float destinations rounded to integer; no scaling or color enhancement',
              'animation_trace_inputs': 'Explicit seed1, original reset RNG consumption, no external random calls, host sine, one native step per call. Not matched to a reference timestamp.',
              'ps2_runtime_observed': False, 'xbox_runtime_observed': False,
              'pixel_equivalence_claimed': False}
    (out / 'layout_preview_manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'frames': frames, 'pixel_equivalence_claimed': False}, indent=2))

if __name__ == '__main__':
    main()
