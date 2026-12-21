"""Build isolated, deterministic render comparisons from local test scenes."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,hashlib,json,re,shutil,subprocess,sys,struct

HERE=Path(__file__).resolve().parent
LAB=HERE/'runs/boot-focus'
sys.path.insert(0,str(HERE.parent))
from build import build,DIST,XISO,digest
from boot.stage import substitute as sub
import client_disc
from package import player_files

def record(work):
    shutil.copyfile(HERE/'frame_intervals.inc',work/'frame_intervals.inc')
    app=work/'main.c'
    text=sub(app.read_text(),'static unsigned previous_ms;','#include "frame_intervals.inc"\nstatic unsigned previous_ms;')
    app.write_text(sub(text,'        frontiers_stage[5]++;','        frontiers_stage[5]++;\n        note_frame();'))
    streams=work/'media.cpp'
    t=sub(streams.read_text(),'namespace {','''extern "C" void note_media(unsigned,unsigned,unsigned,unsigned,unsigned);
namespace {
unsigned media_world_id;
bool traced_read(const client::File &file,unsigned kind,unsigned at,void *to,unsigned count){
    unsigned elapsed=frame_counts.read_ms;
    bool ok=file.read(at,to,count);
    note_media(kind,media_world_id,at,count,frame_counts.read_ms-elapsed);
    return ok;
}''')
    t=sub(t,'bool open_zone_assets(unsigned world){','bool open_zone_assets(unsigned world){\n    media_world_id=world;')
    t=sub(t,'geometry[kind].read(at,bytes+start,n)','traced_read(geometry[kind],kind,at,bytes+start,n)')
    t=sub(t,'texture[kind].read(s->offset,target,s->bytes)','traced_read(texture[kind],kind+4,s->offset,target,s->bytes)')
    if (work/'mesh_stream.hpp').exists():
        t=sub(t,'geometry[MEDIA_WORLD].read(at,dest,n)','traced_read(geometry[MEDIA_WORLD],MEDIA_WORLD,at,dest,n)')
    streams.write_text(t)
    f=work/'field.cpp'
    shutil.copyfile(HERE/'field_capture.hpp',work/'field_capture.hpp')
    t=sub(f.read_text(),'void lobby_start(unsigned title_frames);',
          '#define RECORD_SCENE\n#include "field_capture.hpp"\nvoid lobby_start(unsigned title_frames);')
    t=sub(t,'    actors_submit(&a);','    capture_actor(a);\n    actors_submit(&a);')
    t=sub(t,'void draw_scene(){','void draw_scene(){\n    working.count=0;')
    t=sub(t,'    actors_trails();','    record_field(view,s.player.world,g.tick);\n    actors_trails();')
    f.write_text(t)
    import observe_display
    observe_display.install(work)

def recorder(name,root,media=None,music=False,layer=False):
    sources=media_info(media)
    d=root/name
    d.mkdir()
    build(fixture=(d,record))
    (d/'recording.json').write_text(json.dumps(dict(media=sources,music=music),indent=2))
    if layer:
        import session_layer
        session_layer.create(root,name)
    else:client_disc.create(root,DIST/'EQOA',name,fast=True,recorder=d/'default.xbe',media=media,music=music)
    print('Render capture fixture',d)

def image_input(source,alternate):
    if alternate is None:return source
    alternative=alternate/source.name
    # Use the exact set of game data files supplied by the packager.
    # Builders, maps, temporary files and host data stay outside the image.
    return alternative if alternative.is_file() else source

def media_info(folder):
    if folder is None:return None
    data=folder.resolve(strict=True)
    result={}
    for file in player_files():
        rel=file.relative_to(DIST/'EQOA')
        path=data/file.name
        if rel.parts[0]=='data' and path.is_file():
            with path.open('rb') as f:result[file.name]=hashlib.file_digest(f,'sha256').hexdigest()
    required={f'{stem}.{ext}' for stem in ['actors',*(f'w{i}' for i in range(7))] for ext in ('geo','idx','tex')}
    if not required<=result.keys():raise ValueError('Incomplete staged geometry')
    return dict(source=str(data),files=result)

def compare(name,frames,profile=False,media=None,*,inspection=None,legacy=False,readback=False,schedule=False,open_rooms=False,actors=False,paired=False,lod=None,world=None,baseline_06c=False,sky_probe=None,swarm=False,storage=False,actor_sampler=False,refresh=False,restart=None,layer=False,ground=None):
    inputs=media_info(media)
    d=LAB/name
    iso=LAB/(name+('.qcow2' if layer else '.iso'))
    if layer and (not media or not re.fullmatch(r'[a-z]+[0-9]+[a-z]*',name)):
        raise ValueError('Private layer requires compact media and a short lab name')
    if iso.exists():raise FileExistsError(iso)
    d.mkdir()
    data=[]
    worlds=set()
    if inspection:
        if frames:raise ValueError('Choose cameras or field recordings')
        worlds.update(p['world'] for p in inspection)
    for f in frames:
        v=f.read_bytes()
        sig,size,seq,n,w,tick=struct.unpack_from('<6I',v)
        if (sig!=0x31464358 or size!=len(v) or size!=22808 or w>6 or not 1<=n<=64 or
            struct.unpack_from('<I',v,size-4)[0]!=seq):
            raise ValueError(f)
        worlds.add(w)
        data.append(v)
    def prepare(work):
        if actor_sampler or storage or swarm or world in ('span','axes','quad'):
            from reviewed import checked_06d
            for item in checked_06d().iterdir():
                shutil.copyfile(item,work/item.name)
        if refresh and str(refresh).startswith(('send','skin','pages')):
            from reviewed import checked_06f
            for item in checked_06f().iterdir():
                shutil.copyfile(item,work/item.name)
        elif refresh or restart or world=='combined':
            from reviewed import checked_06e
            for item in checked_06e().iterdir():
                shutil.copyfile(item,work/item.name)
        if baseline_06c:
            from reviewed import checked_06c
            for item in checked_06c().iterdir():
                shutil.copyfile(item,work/item.name)
        if legacy:
            from inspect_views import restore_05a
            restore_05a(work)
        if lod or world in ('stream','fixed','sampler','pose'):
            from reviewed import restore_experiment
            restore_experiment(work,110 if world in ('stream','fixed') else 113)
        if lod in ('near','full','sweep','track') or world in ('sampler','pose'):
            import near_trial
            near_trial.prepare(work,d,inputs,lod=='full')
        elif lod=='base':
            from lod_trial import prepare as try_lod
            try_lod(work,d,inputs,lod)
        if profile:
            for name in ('video.c','actors.cpp'):
                source=work/name
                source.write_text('#define PROFILE_RENDER\n'+source.read_text())
        if schedule:
            from measure_pacing import prepare as measure
            measure(work)
        if actors:
            from actor_costs import prepare as actor_clocks
            actor_clocks(work)
        if open_rooms:
            f=work/'region.cpp'
            text=sub(f.read_text(),'outside=portals(part,room,view);','outside=true;')
            text=sub(text,'covers.reset(m,active&&header.world<6);','covers.reset(m,false);')
            f.write_text(sub(text,'    prepare_scenery(eye,range);','    prepare_scenery(eye,range);scenery.overflow=true;'))
        for file in ['scene_replay.inc','field_capture.hpp']:
            shutil.copyfile(HERE/file,work/file)
        if refresh:
            import refresh_trial
            refresh_trial.prepare(work,d,refresh if isinstance(refresh,str) else 'early')
        if storage:
            import disk_trial
            disk_trial.prepare(work,d)
        if swarm:
            import swarm_trial
            swarm_trial.prepare(work,d,frames)
        if sky_probe:
            field=work/'scene_replay.inc'
            code=field.read_text()
            body=(HERE/'sky_probe.inc').read_text()
            if sky_probe in ('storm','hours'):
                # Pure sky comparison. Neither geometry nor shelter is in the
                # scene. Retain the real grid, models, textures and palette.
                body='#define PROBE_'+sky_probe.upper()+'\n'+body
                if sky_probe=='hours':
                    f=work/'sky.cpp'
                    f.write_text(sub(f.read_text(),'for(unsigned k=plane;k<5;k++){',
                                                  'for(unsigned k=plane;k<2;k++){'))
                    code=sub(code,'draw_background(&view,1);','draw_background(&view,0);')
                code=sub(code,'loaded=media_open_world(shot.world,view.walker);','loaded=view.supported;')
            code=sub(code,'static void compare_scene(',body+'\nstatic void compare_scene(')
            code=code[:code.index('    unsigned clear=sky_prepare(&view,shot.world,shot.tick,shot.weather.hour,0,nullptr);\n    lighting=shot.weather;\n    // Old samples')]+(
                 '    unsigned clear=probe_sky(selected);\n'+code[code.index('    scene_phase(1);'):])
            code=code[:code.index('    // The test controls')]+(
                 '    scene_phase(4);scene_phase(5);\n'+code[code.index('    scene_phase(6);'):])
            field.write_text(code)
        if world:
            import world_cost
            world_cost.prepare(work,d,world)
            if world=='daylight':
                import daylight_trial
                daylight_trial.prepare(work,d,frames)
        if paired:
            import paired_actor
            paired_actor.prepare(work)
        if readback or inspection:
            # CPU readback is restricted to the offline test image.
            # Never pause Vulkan while it downloads a render target.
            with (work/'video.c').open('a') as video:
                video.write('\n'+(HERE/'inspection_frame.inc').read_text())
        if readback and not inspection:
            field=work/'scene_replay.inc'
            code=sub(field.read_text(),'    if(hit(X)){selected=',
                     '    static bool capture=false;\n    if(hit(PAD_RIGHT))capture=true;\n'
                     '    if(hit(X)){capture=false;selected=')
            code=sub(code,'    video_end();',
                     '    if(capture)inspect_frame(20+selected);\n    video_end();')
            field.write_text('extern "C" void inspect_frame(unsigned scene);\n'+code)
        if restart:
            from actor_restart import prepare as stage_reload
            stage_reload(work,d,restart)
        if actor_sampler:
            from actor_sampler import prepare as stage_actor_filter
            stage_actor_filter(work,d)
        if lod=='sweep':
            near_trial.sweep(work)
        if lod=='track':
            near_trial.track(work,d)
        blob=work/'recorded_views.hpp'
        with blob.open('w') as h:
            if inspection:
                from inspect_views import write_cameras
                shutil.copyfile(HERE/'inspection.inc',work/'scene_replay.inc')
                if ground is not None:
                    test=work/'scene_replay.inc'
                    t=sub(test.read_text(),'    scene_phase(4);','    if(selected&1)media_flora(view.camera_origin,view.combined);\n    scene_phase(4);')
                    test.write_text(sub(t,'    sky_draw(&view);','    draw_background(&view,0);'))
                write_cameras(h,inspection)
            else:
                h.write('const unsigned char recorded_views[]['+str(len(data[0]))+']={\n')
                for v in data:
                    h.write('{\n')
                    for i in range(0,len(v),48):h.write(','.join(map(str,v[i:i+48]))+',\n')
                    h.write('},\n')
                h.write('};\n')
        f=work/'field.cpp'
        t=sub(f.read_text(),'extern "C" void game_init(',
              '#include "scene_replay.inc"\nextern "C" void game_init(')
        # Keep the normal loop linked so unused UI and play data are not
        # discarded. The replay must compete for RAM like the full client.
        site='    g.tick=now;input(pad);performance.update();'
        t=sub(t,site,'    static volatile bool recording=true;\n    if(recording){compare_scene(pad,now);return;}\n'+site)
        f.write_text(t)
        # Save the small set of hot paths so an older working revision can be compared.
        for name in ('mesh_stream.hpp','near_texture.h','near_texture_ids.h','page_gap.h','scenery_pages.h'):
            if (work/name).exists():shutil.copyfile(work/name,d/name)
        for file in ['video.c','actors.cpp','region.cpp','field.vp','gpu_setup.inc','media.h','media.cpp',
                     'frustum.hpp','near_clip.h','clip_triangles.h','mesh_share.hpp','command_stream.h','stream_layout.h','render_profile.h','scenery.inc','sky.h','overlay.inc','Makefile','surface_order.h','scenery_groups.inc','uv_scroll.h',
                     'camera_visibility.hpp','sight.hpp','scene_replay.inc','shadow.hpp','sky.cpp','actors.h',
                     'walk_bridge.cpp','walk_bridge.hpp','occlusion.hpp','actor_bounds.hpp','shared_pose.hpp','posed_vertices.h','actor_spans.h']:
            shutil.copyfile(work/file,d/file)
    build(fixture=(d,prepare))
    layer_info=None
    if layer:
        import fixture_layer
        layer_info=fixture_layer.produce(d,inputs,create=True)
    else:
        with TemporaryDirectory(dir=d) as tmp:
            root=Path(tmp)
            shutil.copyfile(d/'default.xbe',root/'default.xbe')
            for file in player_files():
                rel=file.relative_to(DIST/'EQOA')
                m=re.match(r'w([0-6])\.',file.name)
                if rel.parts[0]!='data' or m and int(m[1]) not in worlds:continue
                if sky_probe in ('storm','hours') and m and rel.suffix!='.grid':continue
                (root/rel).parent.mkdir(exist_ok=True)
                shutil.copyfile(image_input(file,media),root/rel)
            if ground is not None:
                for w in worlds:
                    for ext in ('flr','geo','tex'):
                        name=f'g{w}.{ext}'
                        shutil.copyfile(ground/name,root/'data'/name)
            with (d/'disc.log').open('wb') as log:
                subprocess.run([XISO,'-m','-c',root,iso],stdout=log,stderr=subprocess.STDOUT,check=True)
    with iso.open('rb') as stream:
        sha=hashlib.file_digest(stream,'sha256').hexdigest()
    record={'start':'replay','profile':profile,'media':inputs,'xbe':digest(d/'default.xbe'),'disc':sha,
            'renderer':'05a' if legacy else '06c' if baseline_06c else 'current','deferred_readback':readback,'schedule':schedule,'open_rooms':open_rooms,'actor_costs':actors,'paired_actors':paired,'lod_trial':lod,'world_trial':world,'sky_probe':sky_probe,'swarm_probe':swarm,'storage':storage,'refresh':refresh,'restart':restart,'actor_sampler':actor_sampler,
            'samples':inspection or [dict(file=str(f),sha256=digest(f)) for f in frames]}
    if layer:record['layer']=layer_info
    (d/'build.json').write_text(json.dumps(record,indent=2)+'\n')
    print('Replay',iso,iso.stat().st_size)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    p.add_argument('--record',type=Path)
    p.add_argument('--readback',action='store_true',help='Copy finished snapshots only after the timing window')
    p.add_argument('--sky-probe',choices=['origin','storm','hours'],help='Diagnostic background-only camera or weather controls')
    p.add_argument('--open-rooms',action='store_true',help='Disable occluders, portals and placement shortlists during replay')
    p.add_argument('--baseline-06c',action='store_true',help='Read only from the archived 06c client source for game logic')
    p.add_argument('--legacy',action='store_true',help='Use the archived 05a renderer for a matched replay')
    p.add_argument('--music',action='store_true',help='Keep the field soundtrack on the private recorder image')
    p.add_argument('--views',type=Path,nargs='+')
    p.add_argument('--media',type=Path,help='Alternate complete geometry directory for this private replay')
    p.add_argument('--lod-trial', choices=('base','control','near','full','sweep','track'),help='Isolated texture sampling experiment')
    p.add_argument('--schedule',action='store_true',help='Accumulate stage and presentation wait times during timing replays')
    p.add_argument('--world-trial',choices=['stream','fixed','sampler','pose','daylight','span','axes','quad','combined'],help='Clock four alternated world drawing strategies in a private replay')
    p.add_argument('--restart',choices=['pictures','cost'],help='Reload actor animation tables for each pose')
    p.add_argument('--refresh',nargs='?',choices=('early','balanced','confirm','queue','guarded','acquired','send2','send4','send8','send16','send32','skin1','skin2','skin3','pages1','pages1turn','skin1turn','pages1auditturn','pages2turn','pages2auditturn','pages2auditresetturn','pages1auditresetturn','pages2resetturn','pages1resetturn','pages2bankturn','pages1bankturn','pages2guardturn','pages1guardturn','pages2safeturn','pages1safeturn','pages1surveyturn','pages2surveyturn','pages2bankphototurn','pages2guardphototurn','pages2guarddetailsturn','pages2colordetailsturn','pages2colorturn'),const='early',help='Observe scanout during a fixed 14-camera playback')
    p.add_argument('--storage',action='store_true',help='Compare geometry reads in cold world caches')
    p.add_argument('--swarm-probe',action='store_true',help='Compare particle-only actors with and without header reads')
    p.add_argument('--paired-actors',action='store_true',help='Alternate stock and trial vertex loops during playback')
    p.add_argument('--actor-costs',action='store_true',help='Add per-stage actor costs to a --schedule timing run')
    p.add_argument('--profile',action='store_true',help='Measure costs of individual drawing paths')
    p.add_argument('--layer',action='store_true',help='Reuse the validated lab media under a private xemu executable layer')
    a=p.parse_args()
    if a.layer and (not a.media or not (a.views or (a.record and a.music))):
        p.error('Use private media and either a replay or an isolated field recording with music')
    if a.layer and a.record:
        import session_layer
        session_layer.paths(a.record.resolve(strict=True),a.name)
    if not re.fullmatch('[a-z][a-z0-9-]+',a.name):p.error('Use a unique test name')
    if a.restart and (not a.views or len(a.views)!=14 or not a.profile or a.schedule or a.record or
                      a.refresh or a.storage or a.swarm_probe or a.sky_probe or a.legacy or a.baseline_06c or
                      a.lod_trial or a.world_trial or a.open_rooms or a.readback!=(a.restart=='pictures')):
        p.error('Use 14 views with --profile. Only pictures requires --readback.')
    if a.refresh and a.storage:p.error('Select a single experiment')
    if (a.refresh or a.storage) and (not a.views or len(a.views)!=14 or not a.profile or a.schedule or a.readback or a.record or a.swarm_probe or a.sky_probe or a.legacy or a.baseline_06c or a.lod_trial or a.world_trial or a.open_rooms):p.error('Use an isolated storage replay with --profile and 14 views')
    if a.swarm_probe and (not a.views or not a.profile or not a.readback or a.record or a.sky_probe or a.legacy or a.baseline_06c or a.lod_trial or a.world_trial or a.open_rooms):p.error('Use a dedicated particle replay with --profile --readback')
    if a.lod_trial=='track' and (not a.readback or not a.views):p.error('Use --readback --views')
    if a.lod_trial=='sweep' and (not a.readback or not a.views or len(a.views)!=1):p.error('One fixed camera required')
    if a.sky_probe and (not a.readback or not a.views or len(a.views)!=14 or len(set(a.views))!=1 or a.lod_trial or a.world_trial):p.error('Sky probe expects a single recorded view repeated 14 times and --readback')
    if a.baseline_06c and (a.legacy or a.lod_trial or a.world_trial or a.record):p.error('Select a 06c replay only')
    if a.open_rooms and not a.views:p.error('--open-rooms requires a replay')
    if a.world_trial and (a.legacy or a.record or a.actor_costs or not a.schedule or a.lod_trial):p.error('Use --world-trial with only a current scheduled replay')
    if a.lod_trial and (a.legacy or a.record or a.paired_actors):p.error('Use a dedicated current scene replay')
    if a.paired_actors and not a.actor_costs:p.error('Use --actor-costs for paired trials')
    if a.actor_costs and (not a.schedule or a.legacy or a.record):p.error('Use --schedule with a current timing replay')
    if a.schedule and (not a.views or not a.profile or a.readback):p.error('Use --views --profile without readback')
    if a.record and (a.readback or a.legacy):p.error('These switches require --views')
    if a.record and not a.views:recorder(a.name,a.record.resolve(strict=True),a.media,a.music,a.layer)
    elif a.views and not a.record:compare(a.name,a.views,a.profile,a.media,readback=a.readback,legacy=a.legacy,schedule=a.schedule,actors=a.actor_costs,paired=a.paired_actors,lod=a.lod_trial,world=a.world_trial,open_rooms=a.open_rooms,baseline_06c=a.baseline_06c,sky_probe=a.sky_probe,swarm=a.swarm_probe,storage=a.storage,refresh=a.refresh,restart=a.restart,layer=a.layer)
    else:p.error('Choose --record or --views')

if __name__=='__main__':main()
