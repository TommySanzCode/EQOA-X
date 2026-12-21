"""Rebuild verified measurements and unedited image links for 06d."""
from pathlib import Path
import json
import math
import shutil
from PIL import Image
import check_cloud_pixels
import check_sky_tint
import daylight_report
import report_checks
import sky_report
import stream_report
import turn_report
from field_routes import heading_error
from report_graphics import LAB, COLD, RUNS, BUILDS, read, complete, check, compare, digest
from reviewed import checked_06c, checked_06d

BUILD = BUILDS / 'Build-06d'
HOST = RUNS / 'local-kkpz_dwr'
CLIENT = HOST / 'pad04/boot-glhrghin'
WALK = HOST / 'pad04/boot-jz6438m5'
PRIOR = HOST / 'pad04/boot-trey2wpe'
PHOTO = HOST / 'pad04/boot-15icv8g6'
EARLY = HOST / 'pad04/boot-y8hls9yo'
COLD_START = LAB / 'package06d/boot-dsglvpy4'
FIRST_SWEEP = 'boot-9cqed293'


def all_frames(folder,report):
    # Some arrivals load an entire different world. Report the gaps between
    # walks as well as the controller windows so the player can see both.
    views=[json.loads(line) for line in (folder/'startup.jsonl').read_text().splitlines()]
    frames=[v for row in views for v in row.get('intervals',[])]
    check(frames and not report['unmeasured_poll_gaps'] and
          all(y['frame']==x['frame']+1 for x,y in zip(frames,frames[1:])), 'Dropped intervals')
    moving=set()
    for group in report['sets']:
        for test in group['entries']:
            span=set(range(test['start'],test['end']+1))
            check(len(span)==test['frames'] and moving.isdisjoint(span),'Overlapping route intervals')
            moving.update(span)
    play=[v for v in frames if v['scene']==5]
    check(moving.issubset({v['frame'] for v in play}),'Route outside gameplay')
    def summarize(items):
        return dict(frames=len(items),long_frames=sum(v['ms']>=100 for v in items),
                    max_ms=max(v['ms'] for v in items),errors=sum(v['errors'] for v in items))
    slow=[{k:v[k] for k in ('frame','ms','read_ms','reads','bytes','actors_drawn','scenery_drawn')}
          for v in play if v['ms']>=100 and v['frame'] not in moving]
    return dict(all=summarize(frames),menus_and_loading=summarize([v for v in frames if v['scene']!=5]),
                moving=summarize([v for v in play if v['frame'] in moving]),
                outside=summarize([v for v in play if v['frame'] not in moving]),
                other_slow=slow)


def moving():
    disc=read(HOST/'live129-pack.json')['disc']
    complete(WALK,disc)
    check(digest(HOST/'live129.iso')==disc,'Field disc hash')
    data=stream_report.report(WALK,129)
    check(data==read(LAB/'live129-report.json'),'Field interval drift')
    data['coverage']=all_frames(WALK,data)
    a,b,c,d,e=data['sets']
    for label,t in [('pace',a),('repeat',b),('third',c)]:
        motion=report_checks.moving(label+'129',WALK)
        check(len(t['entries'])==24 and motion['frames']==t['frames'] and
              abs(motion['median_pass_fps']-t['median_fps'])<=.0051,'Full route set')
        for trial,v in zip(t['entries'],motion['passes'],strict=True):
            check(all(trial[k]==v[k] for k in ('world','zone','frames','fps')),'Unmatched walk')
            trial.update(run=v['run'],travel=v['distance'])
        t['on_target']=sum(p['fps']>=30 for p in t['entries'])
    compare_heading=[]
    for i in range(12):
        old=read(PRIOR/f'pace121-{i:02d}.json')
        now=read(WALK/f'third129-{i:02d}.json')
        ref=old['arrival']['direction']
        match=now['alignment']
        error=math.degrees(heading_error(ref,now['arrival']['direction']))
        check(match['goal']==ref and old['point']==now['point'] and abs(error-match['error_deg'])<1.e-7
              and abs(error)<=5,'Mismatched heading')
        def fields(s):
            return dict(hour=s['arrival']['hour'],count=s['arrival']['actors'],
                        fps=[v['fps'] for v in s['passes']],
                        drawn=[v['median']['actors_drawn'] for v in s['passes']],
                        scenery=[v['median']['scenery_drawn'] for v in s['passes']])
        compare_heading.append(dict(world=now['point']['world'],zone=now['point']['zone'],
                                    difference=round(error,3),prior=fields(old),now=fields(now)))
    data['headings']=compare_heading
    for label,group in [('cross',d),('recross',e)]:
        for v,p in zip(group['entries'],report_checks.crossing(label+'129',WALK),strict=True):
            check(v['fps']==p['fps'] and v['frames']==p['frames'],'Crossing mismatch')
            v.update(start_zone=p['start'],end_zone=p['end'],distance=p['travel'])
    restored=read(WALK/'return-position.json')
    check(math.dist(restored['initial']['feet'],restored['returned']['arrival']['feet'])<.01 and
          math.dist(restored['before_build']['feet'],restored['final']['arrival']['feet'])<.01,
          'Unexpected ending position')
    sky=json.loads(json.dumps(check_sky_tint.compare(WALK)))
    check(sky==read(LAB/'sky129.json'),'Sky measurements')
    data['sky']={k:v for k,v in sky.items() if k!='views'}
    return data


def release():
    checked_06d()
    tags=[*turn_report.TURN,*sky_report.ORIGIN,*sky_report.CLIMATE,
          *daylight_report.CAPTURES,FIRST_SWEEP,LAST_SWEEP,FINAL_TURN,HOURS]
    r=report_checks.release('06d',HOST,CLIENT,COLD_START,'live129',tags)
    check(r==read(LAB/'release06d.json'),'Changed release checks')
    for d in (PHOTO,EARLY):
        status=read(d/'status.json')
        check(status['sha256']==read(CLIENT/'status.json')['sha256'] and status['stock_ram']==64,
              'Unexpected visual client')
        raw=[json.loads(s) for s in (d/'startup.jsonl').read_text().splitlines()]
        check(any(row.get('scene')==5 for row in raw) and any(row.get('state_error')=='timed out' and
              row['seconds']>100 for row in raw),'Incomplete lab incident record')
    r['interrupted']=[d.name for d in (EARLY,PHOTO)]
    r['earlier_saved_window']=read(PHOTO/'report06d.json')
    r['note']='Two earlier runs timed out during external display reads. The completed rejoin run skipped display reads in the world.'
    return r

LAST_SWEEP = 'boot-pxgcgnjy'
FINAL_TURN = 'boot-y2zoj4vm'
HOURS = 'boot-zeumvc0i'
PHOTOS = {
    "town": "1797778227867665800.png",
    "turned": "1797778236526444700.png",
    "alley": "1797778245602245100.png",
    "skyup": "1797778253454788900.png",
    "face": "1797778262724866700.png",
    "townlate": "1797778276024884500.png"
}


def fixed():
    turn=turn_report.report()
    check(turn==read(LAB/'turn123-report.json'),'Turn report changed')
    images=sky_report.compare()
    check(images==read(LAB/'sky-images128.json'),'Sky image changes')
    day=daylight_report.run()
    check(day==read(LAB/'day128.json'),'Light measurements changed')
    gradient=read(LAB/'sky127.json')
    check(gradient['current']['source']==digest(checked_06d()/'sky.cpp') and
          gradient['before']['source']==digest(checked_06c()/'sky.cpp') and
          gradient['current']['sha256']==gradient['before']['sha256'] and
          gradient['current']['matches']==gradient['current']['unmodified_tints'],'Sky data drift')
    group=read(LAB/'stream128.json')
    check(group['shared_visibility_sha256']==digest(checked_06d()/'occlusion.hpp') and
          all(digest(checked_06d()/k)==v for k,v in group['source'].items()),'Read grouping inputs')
    edges=[]
    cloud=check_cloud_pixels.inspect(HOURS,edges)
    check(cloud==read(LAB/'cloud130.json'),'Cloud color drift')
    check(len(edges)==cloud['beyond_two']==7 and
          all(e['top'] and not e['bottom'] and e['background'] and e['view']==2*i and
              (e['x'],e['y'])==(500,368) for i,e in enumerate(edges)),
          'New color errors or unexpected cloud coverage')
    cloud['edges']=edges
    final=compare(turn_report.TURN[1],FINAL_TURN,True)
    region=turn_report.sweep(FIRST_SWEEP,LAST_SWEEP)
    return dict(turn=turn,release_turn=final,regions=region,daylight=day,
                sky_motion=images,sky_vertices=gradient,cloud=cloud,reads=group)


def export_images(out):
    def source(tag,i):
        cap=COLD/tag
        return cap/read(cap/'replay.json')['views'][i]['image']
    paths={name:PHOTO/v for name,v in PHOTOS.items()}
    paths['violet']=EARLY/'1797778019004995600.png'
    for name,tag in zip(('earlier','revised'),sky_report.CLIMATE):
        paths[name+'-rain']=source(tag,3)
        paths[name+'-horizon']=source(tag,2)
    paths['tavern']=source(FINAL_TURN,6)
    paths['full']=source(turn_report.TURN[1],6)
    for i in range(7):
        paths[f'hour-{i}']=source(HOURS,2*i+1)
    images={}
    for k,origin in paths.items():
        with Image.open(origin) as pic:
            check(pic.format=='PNG' and pic.size==(640,480),'Unexpected gallery image')
            pic.verify()
        dst=out/(k+'.png')
        if not dst.exists():shutil.copyfile(origin,dst)
        check(digest(dst)==digest(origin),'Gallery copy mismatch')
        images[k]=dict(file=dst.name,capture=origin.parent.name,original=origin.name,sha256=digest(dst))
    return images


def collect():
    results=dict(motion=moving(),fixed=fixed(),package=release())
    results['scope']='64 MiB xemu. The moving recorder and controlled views are diagnostic builds. The package report uses the release binary on an isolated host. Physical console timing and PS2 pixel parity remain unverified.'
    out=BUILD/'Test-Results'
    out.mkdir(exist_ok=True)
    results['images']=export_images(out)
    clean=json.loads(json.dumps(results,allow_nan=False))
    path=out/'graphics.json'
    if path.exists():check(read(path)==clean,'Report differs from published data')
    else:
        with path.open('x',encoding='utf-8') as f:json.dump(clean,f,indent=2)
    print(len(results['images']),'image receipts verified',path)


if __name__=='__main__':collect()
