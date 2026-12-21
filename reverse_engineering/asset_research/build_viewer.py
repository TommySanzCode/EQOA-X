"""Build a self-contained, offline diagnostic viewer from bounded decoded examples."""
import base64
import hashlib
import json
from pathlib import Path
from viewer_world import assemble_scene

BASE = Path(__file__).resolve().parent


def data_url(path):
    return 'data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode('ascii')


def main():
    mesh = json.loads((BASE / 'mesh_examples/decoded_meshes.json').read_text())
    animations = [json.loads(p.read_text()) for p in sorted((BASE / 'animation_examples').glob('*.json'))]
    pair = json.loads((BASE / 'paired_animation_example.json').read_text())
    target = next(a for a in animations if a['archive'] == pair['archive']
                  and a['sprite']['object_offset'] == pair['sprite']['object_offset'])
    if target['hierarchy'] != pair['hierarchy']:
        raise ValueError('Paired example hierarchy differs from original fixture')
    target['animations'].extend(pair['animations'])
    for item in mesh['meshes']:
        item['archive'] = '/DATA2/DEBUG.CSF'
        item['surface_ids'] = sorted({layer['surface_id'] for i in item['material_indices']
                                      for layer in mesh['materials'][i]['layers'] if layer['surface_id']})
    for path in sorted((BASE / 'character_mesh_examples').glob('*.json')):
        character = json.loads(path.read_text())
        for item in character['meshes']:
            item['archive'] = character['archive']
            item['owner_offset'] = character['sprite_offset']
            item['surface_ids'] = sorted({layer['surface_id'] for palette in character['material_palettes']
                                          for material in palette['materials'] for layer in material['layers']
                                          if layer['surface_id']})
            mesh['meshes'].append(item)
    for surface in mesh['surfaces']:
        surface['preview'] = data_url(BASE / 'mesh_examples' / surface['mipmaps'][0]['png'])
        surface['archive'] = '/DATA2/DEBUG.CSF'
    texture_report = json.loads((BASE / 'character_texture_report.json').read_text())
    for surface in texture_report['surfaces']:
        surface['preview'] = data_url(BASE / 'character_texture_examples' / surface['mipmaps'][0]['png'])
        surface['archive'] = '/DATA/CHAR.ESF'
        mesh['surfaces'].append(surface)
    world = json.loads((BASE / 'world_fixture_examples/decoded_world_fixture.json').read_text())
    for item in world['meshes']:
        item['archive'] = world['source']['iso_path']
        item['surface_ids'] = sorted({layer['surface_id'] for i in world['used_palette_indices']
                                      for layer in world['materials'][i]['layers'] if layer['surface_id']})
        mesh['meshes'].append(item)
    for surface in world['surfaces']:
        surface['preview'] = data_url(BASE / 'world_fixture_examples' / surface['mipmaps'][0]['png'])
        surface['archive'] = world['source']['iso_path']
        mesh['surfaces'].append(surface)
    skin_mesh_index = next(i for i, m in enumerate(mesh['meshes'])
                           if m['archive'] == pair['archive'] and m.get('owner_offset') == pair['sprite']['object_offset'])
    skins = [{'mesh_index': skin_mesh_index, 'example_index': animations.index(target),
              'clip_index': next(i for i, a in enumerate(target['animations']) if a.get('derived_pair'))}]
    skin_document = json.loads((BASE / 'character_mesh_examples/char_sprite_0006aeb9.json').read_text())
    selected_mesh = mesh['meshes'][skin_mesh_index]
    palette = next(p for p in skin_document['material_palettes']
                   if p['dictionary_id'] == selected_mesh['skin_subsprite']['material_palette_id'])
    skins[0]['base_materials'] = [p['layers'][0] for p in palette['materials']]
    if any(m['wrap_mode'] != 0 or m['uv_rate'] != [0.0, 0.0] for m in skins[0]['base_materials']):
        raise ValueError('Base texture fixture exceeded static repeat scope')
    skins[0]['omitted_secondary_layers'] = sum(len(p['layers'])-1 for p in palette['materials'])
    worlds = []
    scene_path = BASE / 'world_scene_examples/decoded_world_scene.json'
    if scene_path.exists():
        scene = json.loads(scene_path.read_text())
        merged, surfaces = assemble_scene(scene, lambda name: data_url(BASE / 'world_scene_examples' / name))
        worlds.append(merged)
        mesh['surfaces'].extend(surfaces)
    data = {'mesh': mesh, 'animations': animations, 'skins': skins, 'worlds': worlds,
            'font_sample': data_url(BASE / 'font_examples/arial_sample.png'),
            'font_atlas': data_url(BASE / 'font_examples/arial_atlas.png')}
    # Script-safe data, including future strings that may contain closing tags.
    payload = json.dumps(data, separators=(',', ':')).replace('<', '\\u003c')
    template = (BASE / 'viewer_template.html').read_text(encoding='utf-8')
    rendered = template.replace('/*__POSE__*/', (BASE / 'viewer_pose.js').read_text())
    rendered = rendered.replace('/*__SKIN__*/', (BASE / 'viewer_skin.js').read_text())
    rendered = rendered.replace('/*__TEXTURE__*/', (BASE / 'viewer_texture.js').read_text())
    rendered = rendered.replace('/*__DATA__*/null', payload)
    out = BASE / 'viewer.html'
    out.write_text(rendered, encoding='utf-8')
    manifest = {'output': str(out), 'bytes': out.stat().st_size,
                'sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
                'meshes': len(mesh['meshes']), 'skeleton_examples': len(animations),
                'scalar_skin_examples': len(skins),
                'skin_base_texture_materials': len(skins[0]['base_materials']),
                'world_scenes': len(worlds),
                'world_scene_vertices': sum(w['vertex_count'] for w in worlds),
                'world_scene_triangles': sum(len(w['triangles']) for w in worlds),
                'pose_selections': sum(len(a['animations']) for a in animations),
                'derived_paired_selections': sum(bool(c.get('derived_pair')) for a in animations for c in a['animations']),
                'base_texture_previews': len(mesh['surfaces']),
                'original_runtime_compared': False}
    (BASE / 'viewer_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest))


if __name__ == '__main__':
    main()
