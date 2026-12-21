"""Build and read a 64 MB Xbox fixture for every gameplay zone, without any player account."""
from pathlib import Path
import argparse
import json
import hashlib
import shutil
import struct
import subprocess
import tempfile
import time
import re
import statistics
from scene_disc import build,sub,LAB,HERE,DIST,XISO,digest,player_files,image_input,media_info

COLUMNS='world zone heading actual room hash variation free_kib load_ms load_textures load_bytes load_world load_vertices warm_ms warm_textures warm_world warm_vertices models triangles calls read_errors texture_errors mesh_errors'.split()

def stage_inputs(work,d,views,visibility,open_rooms):
    """Stage the survey instrumentation for building or independent source comparison."""
    for file in ['screen_check.inc','survey.inc']:
        shutil.copyfile(HERE/file,work/file)
    h=work/'sweep_views.hpp'
    with h.open('w') as f:
        f.write('struct SurveyPoint {unsigned world,zone;float eye[3];};\nstatic const SurveyPoint sweep_views[]={\n')
        for p in views['views']:
            f.write('{%d,%d,{%s}},\n'%(p['world'],p['zone'],','.join(f'{q:.9e}f' for q in p['eye'])))
        f.write('};\n')
    f=work/'field.cpp'
    t=sub(f.read_text(),'extern "C" void game_init(', '#include "survey.inc"\nextern "C" void game_init(')
    # Keep live game allocations reachable to reproduce the field budget.
    site='    g.tick=now;input(pad);performance.update();'
    t=sub(t,site,'    static volatile bool sweeping=true;\n    if(sweeping){survey_frame(now);return;}\n'+site)
    f.write_text(t)
    f=work/'video.c'
    t=sub(f.read_text(),'if(!media_texture(kind,s,v,n))return NULL;',
          'if(!media_texture(kind,s,v,n)){survey_failures[1]++;return NULL;}')
    f.write_text('extern unsigned survey_failures[3];\n'+t+'\n#include "screen_check.inc"\n')
    f=work/'region.cpp'
    text=sub(f.read_text(),'if(!mesh)return;','if(!mesh){survey_failures[2]++;return;}')
    if visibility:
        h=work/'survey.inc'
        h.write_text('#define CHECK_VISIBILITY\n'+h.read_text())
        text='extern "C" unsigned reference_visibility;\n'+text
        group=work/'scenery.inc'
        if 'else if(schedule.enabled){' in group.read_text():
            # Keep both cameras on the same sampler. The reference
            # submits in original order without batching or visibility masks.
            code=sub(group.read_text(),'else if(schedule.enabled){',
                     'else if(schedule.enabled&&!reference_visibility){')
            if 'near_texture_pass(' in code:
                code=sub(code,'        const Surface *s=surfaces(d->mesh)+i;\n        if(!s->indices)continue;\n        material(MEDIA_WORLD',
                      '        Surface selected;\n'
                      '        const Surface *s=near_texture_pass(surfaces(d->mesh)+i,i,obj->base_layers,steps,&selected);\n'
                      '        if(!s->indices)continue;\n        material(MEDIA_WORLD')
            group.write_text('extern unsigned reference_visibility;\n'+code)
        text=sub(text,'covers.reset(m,active&&header.world<6);',
                 'covers.reset(m,!reference_visibility&&active&&header.world<6);')
        if open_rooms:
            # Reference only. Retain the same range, bounds, LOD and winding.
            text=sub(text,'outside=portals(part,room,view);',
                     'outside=reference_visibility||portals(part,room,view);')
        text=sub(text,'    prepare_scenery(eye,range);',
                 '    prepare_scenery(eye,range);\n    bool saved=scenery.overflow;\n'
                 '    if(reference_visibility)scenery.overflow=true;')
        text=sub(text,'}\nextern "C" int media_name_hidden(',
                 '    scenery.overflow=saved;\n}\nextern "C" int media_name_hidden(')
    f.write_text('extern "C" unsigned survey_failures[3];\n'+text)
    for inc in ('scenery_pages.h','page_gap.h'):
        if (work/inc).is_file():shutil.copyfile(work/inc,d/inc)
    for f in ['video.c','region.cpp','actors.cpp','field.vp','media.cpp','gpu_setup.inc','scenery.inc',
              'frustum.hpp','near_clip.h','clip_triangles.h','survey.inc','screen_check.inc','sweep_views.hpp','disk.hpp','actor_spans.h','stream_layout.h','command_stream.h','overlay.inc','surface_order.h','scenery_groups.inc','uv_scroll.h',
              'near_texture.h','near_texture_ids.h','occlusion.hpp','mesh_stream.hpp']:
        shutil.copyfile(work/f,d/f)

def make(name,path,media=None,visibility=False,open_rooms=False,layer=False):
    inputs=media_info(media)
    d=LAB/name
    if layer and (not media or not re.fullmatch(r'[a-z]+[0-9]+[a-z]*',name)):
        raise ValueError('Private layer requires compact media and a short lab name')
    iso=LAB/(name+('.qcow2' if layer else '.iso'))
    if iso.exists():raise FileExistsError(iso)
    d.mkdir()
    views=json.loads(path.read_text())
    for w,expected in views['index_hash'].items():
        source=image_input(DIST/f'EQOA/data/w{w}.idx',media)
        if digest(source)!=expected:raise ValueError('Regenerate or recheck camera list for this data directory')
    def prepare(work):
        stage_inputs(work,d,views,visibility,open_rooms)
    build(fixture=(d,prepare))
    shutil.copyfile(path,d/'views.json')
    layer_info=None
    if layer:
        import fixture_layer
        layer_info=fixture_layer.produce(d,inputs,create=True)
    else:
        with tempfile.TemporaryDirectory(dir=d) as tmp:
            root=Path(tmp)
            shutil.copyfile(d/'default.xbe',root/'default.xbe')
            for file in player_files():
                rel=file.relative_to(DIST/'EQOA')
                if rel.parts[0]!='data':continue
                (root/rel).parent.mkdir(exist_ok=True)
                shutil.copyfile(image_input(file,media),root/rel)
            with (d/'disc.log').open('wb') as log:
                subprocess.run([XISO,'-m','-c',root,iso],stdout=log,stderr=subprocess.STDOUT,check=True)
    meta=dict(start='survey',visibility=visibility,open_rooms=open_rooms,media=inputs,xbe=digest(d/'default.xbe'),disc=digest(iso),cameras=digest(path))
    if layer:meta['layer']=layer_info
    (d/'build.json').write_text(json.dumps(meta,indent=2))
    print('Built',name,'zones',len(views['views']),flush=True)

def read(folder):
    raw=(folder/'survey.bin').read_bytes()
    magic,n,stride,done=struct.unpack_from('<4I',raw)
    cols=COLUMNS+(['reference_models','warm_hash'] if stride==100 else [])
    if magic!=0x31535658 or done!=n or stride!=4*len(cols) or len(raw)!=16+n*stride:
        raise ValueError('Stale or incomplete survey')
    return [dict(zip(cols,row)) for row in struct.iter_unpack('<%dI'%len(cols),raw[16:])]

def report(name,tag='cold',baseline=None):
    root=LAB/tag
    d=LAB/name
    views=json.loads((d/'views.json').read_text())['views']
    meta=json.loads((d/'build.json').read_text())
    dline=time.monotonic()+795
    while True:
        state=json.loads((root/'status.json').read_text())
        path=root/state['capture']
        if state['sha256']!=meta['disc'] or state['stock_ram']!=64:raise RuntimeError('Wrong image or RAM')
        if (path/'survey.bin').is_file():break
        if state['status']=='closed' or time.monotonic()>dline:raise TimeoutError('Survey interrupted')
        time.sleep(1)
    rows=read(path)
    if len(rows)!=4*len(views):raise RuntimeError('Incomplete scan')
    if baseline:
        base=json.loads((root/baseline/'survey.json').read_text())
        if base['meta']['cameras']!=meta['cameras']:
            old=LAB/base['name']/'views.json'
            if digest(old)!=base['meta']['cameras'] or digest(d/'views.json')!=meta['cameras']:
                raise ValueError('Changed camera manifest')
            def poses(items):return [(v['world'],v['zone'],v['room'],v['eye']) for v in items]
            if poses(json.loads(old.read_text())['views'])!=poses(views):raise ValueError('Changed cameras')
    visibility=[]
    failures=[]
    diff=[]
    for i,row in enumerate(rows):
        cam=views[i//4]
        if (row['world'],row['zone'],row['heading'])!=(cam['world'],cam['zone'],i%4):raise ValueError('Out of sequence')
        if (row['actual']!=cam['zone'] or row['room']!=cam['room'] or not row['models'] or not row['variation']
            or row['read_errors'] or row['texture_errors'] or row['mesh_errors'] or not row['free_kib']):
            failures.append(i)
        if meta.get('visibility') and row['warm_hash']!=row['hash']:visibility.append(i)
        if baseline and row['hash']!=base['samples'][i]['hash']:diff.append(i)
    stats={}
    for w in range(6):
        group=[r for r in rows if r['world']==w]
        if not group:continue
        times=sorted(r['warm_world'] for r in group)
        stats[w]=dict(zones=len(group)//4,world_median=statistics.median(times),world_p95=times[int(.95*len(times))],
                      free_min=min(r['free_kib'] for r in group),loads=max(r['load_ms'] for r in group),
                      slowest=max(group,key=lambda x:x['warm_world'])['zone'])
        print(w,stats[w])
    out=dict(name=name,capture=state['capture'],meta=meta,baseline=baseline,stats=stats,failures=failures,changed=diff,visibility=visibility,samples=rows)
    (path/'survey.json').write_text(json.dumps(out,indent=2))
    print(path.name,'views',len(rows),'failures',len(failures),failures[:8],'changed',len(diff),diff[:8])
    if meta.get('visibility'):
        print('Visibility differences',len(visibility),visibility[:30],
              'draws saved',sum(v['reference_models']-v['models'] for v in rows))
    if failures or diff or visibility:raise SystemExit(1)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    p.add_argument('--tag',default='cold')
    p.add_argument('--cameras',type=Path)
    p.add_argument('--against')
    p.add_argument('--media',type=Path)
    p.add_argument('--visibility',action='store_true',help='Compare warm production draws with an exhaustive reference')
    p.add_argument('--open-rooms',action='store_true',help='Also disable room filtering on the reference pass')
    p.add_argument('--layer',action='store_true',help='Keep the validated all157 media and create only a private executable layer')
    a=p.parse_args()
    if a.open_rooms and not a.visibility:p.error('--open-rooms requires --visibility')
    if not re.fullmatch('[a-z][a-z0-9-]+',a.name):p.error('Use a new test name')
    if a.cameras:make(a.name,a.cameras,a.media,a.visibility,a.open_rooms,a.layer)
    else:report(a.name,a.tag,a.against)
