"""Combine the complete route, crossings, intervening loads and direction checks."""
import json
import math
import statistics
from field_routes import heading_error
import check_sky_tint
import report_checks
from report_06d import all_frames
from report_graphics import LAB,read,digest,complete,check
import stream_report

def route(host,track,run,prior,heading_set):
    pack=read(host/f'live{run}-pack.json')
    disc=pack['disc']
    complete(track,disc)
    if 'layer' in pack:
        import session_layer
        check(session_layer.verify(host,f'live{run}')==pack and
              read(track/'status.json')['disc']==f'live{run}.qcow2','Unexpected field layer')
    else:check(digest(host/f'live{run}.iso')==disc,'Field disc hash')
    data=stream_report.report(track,run)
    check(data==read(LAB/f'live{run}-report.json'),'Field interval drift')
    data['coverage']=all_frames(track,data)
    a,b,c,d,e=data['sets']
    for label,t in [('pace',a),('repeat',b),('third',c)]:
        motion=report_checks.moving(label+str(run),track)
        check(len(t['entries'])==24 and motion['frames']==t['frames'] and
              abs(motion['median_pass_fps']-t['median_fps'])<=.0051,'Full route set')
        for trial,v in zip(t['entries'],motion['passes'],strict=True):
            check(all(trial[k]==v[k] for k in ('world','zone','frames','fps')),'Unmatched walk')
            trial.update(run=v['run'],travel=v['distance'])
        t['on_target']=sum(p['fps']>=30 for p in t['entries'])
    compare_heading=[]
    for i in range(12):
        old=read(prior/f'{heading_set}-{i:02d}.json')
        now=read(track/f'third{run}-{i:02d}.json')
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
        for v,p in zip(group['entries'],report_checks.crossing(label+str(run),track),strict=True):
            check(v['fps']==p['fps'] and v['frames']==p['frames'],'Crossing mismatch')
            v.update(start_zone=p['start'],end_zone=p['end'],distance=p['travel'])
    restored=read(track/'return-position.json')
    check(math.dist(restored['initial']['feet'],restored['returned']['arrival']['feet'])<.01 and
          math.dist(restored['before_build']['feet'],restored['final']['arrival']['feet'])<.01,
          'Unexpected ending position')
    sky=json.loads(json.dumps(check_sky_tint.compare(track)))
    check(sky==read(LAB/f'sky{run}.json'),'Sky measurements')
    data['sky']={k:v for k,v in sky.items() if k!='views'}
    walking=[r for item in (a,b,c) for r in item['entries']]
    crossings=d['entries']+e['entries']
    check(len(walking)==72 and len(crossings)==8,'Route count')
    check(all(s['frames'] and s['free_kib']>0 for s in walking+crossings),'No free-memory sample')
    check(data['coverage']['all']['errors']==sum(data['coverage'][key]['errors']
                                                for key in ('moving','outside','menus_and_loading')),
          'Unaccounted file error')
    check(not data['coverage']['all']['errors'],'File error in session')
    def aggregate(rows):
        frames=sum(v['frames'] for v in rows)
        return dict(count=len(rows),target=sum(v['fps']>=30 for v in rows),frames=frames,
                    lowest=min(v['fps'] for v in rows),median=statistics.median(v['fps'] for v in rows),
                    stalls=sum(v['stalls'] for v in rows),peak=max(v['worst'] for v in rows),
                    over50=sum(v['over50'] for v in rows),min_kib=min(v['free_kib'] for v in rows))
    data['walks']=aggregate(walking)
    data['crossings']=aggregate(crossings)
    data['areas']=[]
    for key in dict.fromkeys((r['world'],r['zone']) for r in walking):
        rows=[r for r in walking if (r['world'],r['zone'])==key]
        check(len(rows)==6,'Incomplete location')
        data['areas'].append(dict(world=key[0],zone=key[1],fps=[v['fps'] for v in rows],**aggregate(rows)))
    check(len(data['areas'])==12,'Location count')
    return data
