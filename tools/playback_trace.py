"""Generate an offline action trace and a local scrubber for actual C pose output."""
from collections import Counter
import base64
import csv
import hashlib
import io
import json
import math
import struct
import wave
from asset_formats import require, ee_pcm, wave_info, surface_png, open_archive, objects
from character_playback import ROOT, CHAR, Playback, fixtures, build

OUT = ROOT/'analysis'
ASSET = ROOT/'reverse_engineering/asset_research'
EXAMPLE = 0x6aeb9
BASELINE = '2f729a31f5a54a79ab6a918fbbfd892003e4d0eea9a750fe9f5dcb4cfbb0e9a7'


def data_uri(kind, data):
    return 'data:'+kind+';base64,'+base64.b64encode(data).decode('ascii')


def preview(lib,fixture):
    b = Playback(lib,fixture)
    p = b.player
    frames = []
    for now in range(0,6000,25):
        p.now = now
        if now in (1500,2750):
            b.attack(int(now == 2750),now)
        elif now in (2400,3650,4100,4900,5650):
            slot = {4100:1,4900:2}.get(now,0)
            require(lib.eqoa_set_action(b.sprite,slot,b.scene) != 0xffffffff,'preview action')
        b.tick(now)
        channels = []
        for i,cur in enumerate(p.state.current):
            t = b.current(i)
            channels.append(dict(slot=cur.slot,id=cur.playback,clip=t.clip,mode=t.mode,
                                 frame=t.frame,next=t.next,phase=t.fraction,speed=t.speed,
                                 blend=t.weight if t.blend else None))
        frames.append(dict(ms=now,channels=channels,pose=b.poses()))
    doc = json.loads((ASSET/'character_mesh_examples/char_sprite_0006aeb9.json').read_bytes())
    mesh = doc['meshes'][0]
    palette = next(e for e in doc['material_palettes'] if e['dictionary_id'] ==
                   mesh['skin_subsprite']['material_palette_id'])
    layers = [m['layers'][0] for m in palette['materials']]
    require(all(l['wrap_mode']==0 and l['uv_rate']==[0,0] for l in layers),'layer scope')
    materials = [l['surface_id'] for l in layers]
    images,sounds = {},{}
    needed = {e[3] for e in b.events if e[1]=='play'}
    found_mesh = False
    with open_archive(ROOT/'extracted',CHAR) as (buf,_):
        for obj in objects(buf):
            if obj.offset == mesh['object_offset']:
                require(hashlib.sha256(buf[obj.payload:obj.end]).hexdigest() == mesh['payload_sha256'],
                        'mesh payload mismatch')
                found_mesh = True
            if not (EXAMPLE < obj.offset < b.character.playlist_offset):
                continue
            if obj.kind == 0x1000:
                key, = struct.unpack_from('<I',buf,obj.payload)
                if key in materials:
                    images[key] = data_uri('image/png',surface_png(buf,obj,0))
            if obj.offset in needed:
                _,rate,_,trim,_,_,start,_ = wave_info(buf,obj)
                pcm = ee_pcm(buf[start+16:obj.end-16*trim])
                dst = io.BytesIO()
                with wave.open(dst,'wb') as w:
                    w.setparams((1,2,rate,0,'NONE','NONE'))
                    w.writeframes(pcm)
                sounds[obj.offset] = data_uri('audio/wav',dst.getvalue())
    require(found_mesh and set(images)==set(materials) and set(sounds)==needed,'preview resources')
    require(len(mesh['triangles'])==212 and len(b.bones)==40 and len(frames)==240,'fixture shape')
    payload = dict(mesh=mesh,bones=b.bones,frames=frames,layers=layers,
                   images=images,sounds=sounds,events=b.events)
    page = (ROOT/'tools/playback_template.html').read_text(encoding='utf8')
    for name in ('pose','skin','texture'):
        page = page.replace('/*'+name+'*/',(ASSET/f'viewer_{name}.js').read_text(encoding='utf8'))
    page = page.replace('/*source*/null',json.dumps(payload,allow_nan=False,
                          separators=(',',':')).replace('</','<\\/'))
    (OUT/'playback.html').write_text(page,encoding='utf8')
    return dict(sprite=EXAMPLE,mesh=mesh['object_offset'],frames=len(frames),
                textures=len(images),events=b.events)


def run():
    (OUT/'bin').mkdir(exist_ok=True)
    lib = build(OUT/'bin')
    old = OUT/'host_trace.tsv'
    require(hashlib.sha256(old.read_bytes()).hexdigest()==BASELINE,'baseline trace changed')
    with old.open(newline='') as stream:
        reference = list(csv.DictReader(stream,delimiter='\t'))
    results,events,counts = [],[],Counter()
    example = None
    for f in fixtures(lib):
        b = Playback(lib,f)
        c,p = b.character,b.player
        if c.offset == EXAMPLE: example = preview(lib,f)
        counts['characters'] += 1
        counts['bones_bound'] += len(b.nodes)
        counts['clips_decoded'] += len(b.clips)
        counts['marker_records'] += sum(x.marker_count for x in b.clips)
        counts['paired_characters'] += int(c.skeleton==1)
        b.tick(0)
        for attachment,now in enumerate((100,5300)):
            old_pose = b.poses()
            previous_events = len(b.events)
            before = [t for t in p.trigger_times]
            action = b.attack(attachment,now)
            ch = p.state.current[0]
            live = b.current()
            slot = ch.slot
            expect = reference[len(results)]
            actual = [c.offset,attachment,slot,live.clip,b.entries[slot].sound[0],*b.driver.indices]
            require(actual == list(map(int,expect.values())),f'trace divergence {c.offset}')
            require(live.mode == 1 and live.blend == 1 and live.duration == 250,
                    'unexpected attack initialization')
            require(action == b.sprite.current and ch.playback == b.sprite.playback,'action handle')
            secondary = b.current(1).clip if c.skeleton==1 else -1
            if secondary != -1:
                require(secondary == b.entries[slot].animation[1], 'second clip')
            changed,stop,peak = False,None,0
            for elapsed in range(0,5001,25):
                b.tick(now+elapsed)
                counts['pose_ticks'] += 1
                counts['attack_matrices'] += len(b.nodes)
                if elapsed == 125 and live.mode != 3:
                    require(live.weight==0.5,'transition midpoint')
                if not changed:
                    changed = b.poses() != old_pose
                peak = max(peak,live.frame)
                if lib.eqoa_is_action_complete(b.sprite,action):
                    stop = elapsed
                    break
            require(stop is not None and live.mode == 3 and live.frame == live.next,
                    f'unfinished {c.offset} slot {slot}')
            clip = p.plays[ch.playback].clip.contents
            require(live.frame == clip.frames-1,'incorrect endpoint')
            require(all(math.isfinite(v) for row in b.poses() for v in row),'nonfinite pose')
            require(all(math.isfinite(v) for n in b.nodes for v in n.blend),'nonfinite blend')
            counts['stopped'] += 1
            counts['changed_pose'] += int(changed)
            counts['after_4000_ms'] += int(stop>4000)
            for event in b.events[previous_events:]:
                events.append((c.offset,attachment,*event))
                counts['voice_'+event[1]] += 1
                if event[1] == 'play':
                    require(event[3] in b.entries[slot].sound[:],'unmatched triggered sound')
            marks = [f'{c.triggers[i]:08x}@{t-now}' for i,t in enumerate(p.trigger_times[:len(c.triggers)])
                     if t != before[i]]
            results.append((c.offset,attachment,action,slot,ch.playback,live.clip,secondary,
                            clip.frames,live.rate,live.speed,peak,stop,int(changed),','.join(marks),
                            len(b.events)-previous_events))
    require(len(results)==len(reference)==1136 and example,'incomplete trace')
    hashes = {}
    for name,header,rows in [
        ('playback_trace.tsv','sprite attachment action slot handle clip0 clip1 frames rate speed '
         'last_frame stopped_after_ms pose_changed last_markers_relative_ms sound_calls',results),
        ('playback_sounds.tsv','sprite attachment scene_ms op voice sound gain pan pitch',events)]:
        path = OUT/name
        with path.open('w',encoding='utf8',newline='') as stream:
            writer = csv.writer(stream,delimiter='\t',lineterminator='\n')
            writer.writerow(header.split())
            writer.writerows(rows)
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    report = dict(scope='Scripted type-8 attachments and 25 ms ticks. Reconstructed C playback, '
                        'fixed random samples, supplied attenuation and simulated voices.',
                  baseline_sha256=BASELINE,counts=counts,example=example,hashes=hashes)
    (OUT/'playback.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    run()
