"""Generate the private, portable 06g results from the original captures and manifests."""
import argparse
from collections import Counter
from pathlib import Path
import json
import shutil
from PIL import Image
import display_compare
import evidence_06e
import evidence_06f
import images_06g
import live_display
import page_evidence
import page_report
import report_checks
import scenery_traffic
import session_layer
import compare_guard_photos
import check_queue_damage
from fixture_layer import verify
from report_graphics import LAB,COLD,RUNS,BUILDS,check,read,digest
from reviewed import checked_06f,checked_06g
from walk_compare import route

HOST=RUNS/'local-kkpz_dwr'
PRIOR=HOST/'pad04/boot-jzwri2yj'
SWEEPS=['boot-d06eo2ft','boot-_v2sg_9x']
BUILD=BUILDS/'Build-06g'
PROBES={
    '184':('boot-dar332f9',['boot-oefzdnq6','boot-y4d06bbf'],'boot-dl497gv8'),
    '186':('boot-7_8x97dj',['boot-l452dkbr','boot-xgbr89uh'],'boot-xi63l9n0'),
}
FOCUS=['boot-7pc1k74r','boot-_xjr_nva']


def write_verified(path,value):
    text=json.dumps(value,indent=2,allow_nan=False)+'\n'
    if path.exists():check(read(path)==json.loads(text),'Receipt differs '+path.name)
    else:
        with path.open('x',encoding='utf-8') as f:f.write(text)


def collect_release(boot,client,captures):
    prior,base=checked_06f(),checked_06g()
    check({p.name for p in prior.iterdir()}<={p.name for p in base.iterdir()},'Missing archived files')
    delta=sorted(p.name for p in base.iterdir() if not (prior/p.name).exists() or digest(p)!=digest(prior/p.name))
    check(delta==['connection.inc','page_gap.h','scenery.inc','scenery_groups.inc','scenery_pages.h','video.c'],
          'Different sources')
    tags=SWEEPS+captures+FOCUS
    for audit,timing,other in PROBES.values():tags.extend([audit,other]+timing)
    session_layer.verify(HOST,'live189')
    r=report_checks.release('06g',HOST,client,boot,'live189',tags)
    write_verified(LAB/'release06g.json',r)
    r['size']=(BUILD/'EQOA/client.xbe').stat().st_size
    r['image_size']=(BUILD/'EQOA-Frontiers-06g.iso').stat().st_size
    r['source_changes']=delta
    return r


def gallery(folder,base,captures):
    images=[]
    records=[]
    for capture,count,n in zip(captures,(30,28),(188,190),strict=True):
        compare=images_06g.compare(capture,count,base)
        check(compare==read(LAB/f'images{n}.json') and not compare['changed'],'Unmatched photos')
        raw=read(COLD/capture/'replay.json')
        for view,pic in zip(compare['views'],raw['views'],strict=True):
            src=COLD/capture/pic['image']
            with Image.open(src) as img:
                check(img.format=='PNG' and img.size==(640,480),'Wrong image')
                img.verify()
            path=folder/f'view-{len(images):02d}.png'
            if not path.exists():shutil.copyfile(src,path)
            check(digest(path)==digest(src)==view['new'],'Picture changed after measurement')
            images.append(dict(file=path.name,sha256=view['new']))
            records.append(dict(view,source_index=view['index'],index=len(records),source=capture))
    check(len(images)==58 and len(set(v['world'] for v in records))==6,'Incomplete gallery')
    return images,dict(views=records)


def repair(folder):
    old,fixed,reference='boot-nbylz9yy','boot-dl497gv8','boot-mvbrj90q'
    receipt=LAB/'indices178.json'
    counts=check_queue_damage.pair(old,fixed,reference)
    check(counts==read(receipt) and not counts['counts']['after_reference_diffs']
          and not counts['counts']['other_changes'],'Unrelated changed frame')
    raw=compare_guard_photos.full_frames('boot-yzbw449_','boot-2vq2aazn',receipt)
    check(raw==read(LAB/'compare182.json'),'Changed photograph pairs')
    images=[]
    for item in sorted(raw['captures'],key=lambda v:-v['changed']):
        if not item['changed']:continue
        row={k:item[k] for k in ('camera','step','block','policy','changed','frame')}
        for side in ('before','after'):
            src=COLD/raw[side]/item['file']
            path=folder/f"repair-{len(images)}-{side}.png"
            if not path.exists():shutil.copyfile(src,path)
            check(digest(path)==item[side],'Changed comparison photo')
            row[side]=path.name
            row[side+'_hash']=item[side]
        images.append(row)
    check(len(images)==raw['corrections']==9,'Unexpected comparison count')
    return dict(counts=counts['counts'],pairs=raw['frames'],pixels=raw['verified_pixels'],
                original_repeat_changes=raw['before_repeat_changes'],images=images)


def turns():
    modes={}
    for key,(audit,tags,other) in PROBES.items():
        evidence=page_evidence.verify_pairs(audit,tags,other,True)
        check(evidence==read(LAB/f'evidence{key}.json'),'Changed moving comparison')
        display=display_compare.report(tags)
        places=evidence_06f.worlds(read(LAB/('pages'+key)/'build.json'))
        check(display['totals']==evidence['timed'],'Different timing windows')
        summaries=[]
        for i,view in enumerate(display['cameras']):
            summaries.append(dict(camera=i,world=places[i],policies=view['policies'],draw=view['draw'][14],
                  strips=[evidence_06f.strip(tags[0],i,arm) for arm in (0,1)]))
        modes[key]=dict(cameras=summaries,totals=display['totals'],storage=evidence['timed_bytes'],
                        sources=evidence['controls'],steps=evidence['identical_rgb_steps'],
                        regrouping=evidence['audit_differences'],timed_cost=evidence['timed_cost'])
    worlds=[]
    for w in range(6):
        cameras=[v for v in modes['186']['cameras'] if v['world']==w]
        check(cameras,'Missing world')
        pair=[]
        for arm in (0,1):
            sums=Counter()
            for v in cameras:
                for k in ('frames','shows','blanks','over','extra'):sums[k]+=v['policies'][arm][k]
            pair.append(display_compare.shown(sums))
        worlds.append(dict(world=w,count=len(cameras),pair=pair))
    focus=display_compare.report(FOCUS)
    verify('secrets191')
    checks=page_report.analyze(FOCUS)
    check(not (set(checks['counts'])-{'words','blocks','batches'}),'Unexpected Secrets geometry')
    check(len(focus['cameras'])==14 and len({v['pose'] for v in focus['cameras']})==1 and
          focus['cameras'][0]['pose']==read(LAB/'pages186/build.json')['samples'][11]['sha256'],
          'Different Secrets camera')
    write_verified(LAB/'repeat191.json',focus)
    return modes,dict(worlds=worlds,focus=dict(pair=focus['totals'],blocks=len(FOCUS)*14*2))


def movement(track):
    data=route(HOST,track,189,PRIOR,'third158')
    tallies=live_display.report(track,data)
    check(tallies==read(LAB/'display189.json'),'Unexpected blank or animation count')
    pages=scenery_traffic.analyze(track,data)
    check(pages==read(LAB/'traffic189.json'),'Unexpected residency')
    check(data['coverage']['all']['frames']==tallies['groups']['all']['frames'] and
          data['coverage']['moving']['frames']==tallies['groups']['moving']['frames'],'Frame count mismatch')
    old=read(BUILDS/'Build-06f/Test-Results/graphics.json')['motion']
    check(old['folder']==PRIOR.name and old['run']==158,'Previous walk reference')
    for area,prior,aligned in zip(data['areas'],old['areas'],data['headings'],strict=True):
        check(all(area[k]==prior[k]==aligned[k] for k in ('world','zone')) and
              area['fps'][-2:]==aligned['now']['fps'] and prior['fps'][-2:]==aligned['prior']['fps'],
              'Different location or pass order')
        area['previous']={k:v for k,v in prior.items() if k!='previous'}
    return dict(motion=data,previous=old['walks'],display=tallies,traffic=pages)


def survey_sources(base):
    """Recreate each stored file with the exact reference-only switches."""
    import survey
    import tempfile
    folder=LAB/'all187'
    meta=read(folder/'build.json')
    views=read(folder/'views.json')
    check(meta['visibility'] and meta['open_rooms'] and views==read(LAB/'cams90.json'),
          'Different survey controls')
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)/'source'
        out=Path(tmp)/'inputs'
        out.mkdir()
        shutil.copytree(base,work)
        survey.stage_inputs(work,out,views,True,True)
        staged={p.name for p in out.iterdir()}
        stored={p.name for p in folder.iterdir() if p.suffix in ('.inc','.h','.hpp','.cpp','.c','.vp')}
        check(staged==stored and 'scenery.inc' in staged,'Missing survey inputs')
        for name in sorted(staged):
            check((folder/name).read_text()==(out/name).read_text(),'Different survey source '+name)
    return len(staged)


def scenes(captures):
    base=checked_06g()
    verify('all187')
    survey_sources(base)
    regions=evidence_06e.regions(*SWEEPS,'boot-g3bupoib')
    check(regions['regions']==251 and regions['matching_previous']==regions['repeated_fingerprints']==1004
          and regions['errors']==0,'World results changed')
    write_verified(LAB/'regions06g.json',regions)
    root=BUILD/'Test-Results'
    root.mkdir(exist_ok=True)
    shots,images=gallery(root,base,captures)
    trials,mixed=turns()
    return dict(images=shots,fixed=dict(images=images,regions=regions,display=trials),
                mixed=mixed,repair=repair(root))


def collect(boot,client,walk,captures):
    results=dict(package=collect_release(boot,client,captures),**scenes(captures),**movement(walk))
    results['scope']=('64 MiB xemu. The physical console and PS2 visual match remain unverified. '
                      'Cold launch used the complete disc. Gameplay used the same client and assets in a separate direct launch. '
                      'The other measurements use private diagnostics. Timing compares scenery reuse with full copies, both with the index guard. '
                      'The report also includes every changed pair from the sampled low-memory test.')
    encoded=json.dumps(results,allow_nan=False)
    check(not any(v in encoded.lower() for v in ('c:', Path.home().name.casefold(), '10.0.2.2', 'password','username')),
          'Expected portable anonymous measurements')
    write_verified(BUILD/'Test-Results/graphics.json',results)
    print('Checked',len(results['images']),'captures and',len(results['display']['views']),'walks and crossings')
    for k in ('walks','crossings'):print(k,results['motion'][k])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for opt in ('boot','client','walk','poses','cameras'):
        p.add_argument('--'+opt,required=True)
    args=p.parse_args()
    import re
    check(all(re.fullmatch(r'boot-[a-z0-9_-]{8}',item) for item in vars(args).values()),'Capture names only')
    collect(LAB/'package06g'/args.boot,HOST/'pad04'/args.client,HOST/'pad04'/args.walk,[args.poses,args.cameras])
