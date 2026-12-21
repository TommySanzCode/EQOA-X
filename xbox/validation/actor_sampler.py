"""Measure skinned surfaces with known TEX1 bias. Stage changes only in the replay."""
from collections import Counter
import argparse
import json
from pathlib import Path
import shutil
import struct
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from boot.stage import substitute as sub
from check_lod import layers,times_sixteen
from report_graphics import LAB,COLD,BUILDS,check,complete,read,digest
from verify_near_sweep import get

ORIGIN=LAB.parent/'local-kkpz_dwr/pad04/boot-jz6438m5'
TRACKS=[('Halas',677,8),('Rathe',743,7),('Odus',786,8),('Lavastorm',829,7)]
MEDIA=BUILDS/'Build-05/EQOA/data'


def audit():
    exp=LAB/'lod107'
    receipt=read(exp/'receipt.json')
    raw=(MEDIA/'actors.geo').read_bytes()
    keep=Counter()
    other=Counter()
    all_layers=0
    for at,j,p,shape,bias,wrap,blend,layer,tex,prev in layers('actors',exp,receipt):
        all_layers+=1
        alpha,_,_,_,flags=struct.unpack_from('<5B',raw,p+27)
        check(not 65<=flags<=192,'Raw actor material uses a temporary sampler flag')
        scroll=struct.unpack_from('<2f',raw,p+64)
        code=times_sixteen(bias)
        if shape[2]>1 and not (wrap or blend or layer or alpha or flags or any(scroll)):
            check(code==-101,'Unexpected PS2 material bias')
            keep[tex]+=1
        elif code!=-101:other[code]+=1
    check(sum(keep.values())==2150 and len(keep)==501 and all_layers==4298,'Unexpected layers')
    return dict(surfaces=all_layers,admitted=sum(keep.values()),textures=len(keep),bias=-101,
                other_bias={str(k):v for k,v in other.items()},geometry=receipt['checked']['actors.geo'],
                table=receipt['checked']['actors.lod'])


BASE_LAYER="""// The media audit verifies K=-101 for every opaque, non-scrolling
// ordinary character base layer with more than one stored mip. The pass
// in the original mesh determines K even when a costume replaces its dye.
static inline int actor_base_layer(const Surface *s){
    return s->bytes&&s->indices&&s->mips>1&&!s->alpha&&!s->blend&&!s->wrap&&
           !s->layer&&!s->flags&&s->scroll[0]==0&&s->scroll[1]==0;
}

"""
SUPPORT="""    unsigned actor_steps=0;
    if(call->kind==MEDIA_ACTOR&&call->low&&call->high){
        float support[3];
        for(unsigned i=0;i<3;i++)support[i]=m_view[4*i+2]>=0?call->high[i]:call->low[i];
        actor_steps=near_texture_steps(camera_depth(support));
    }
"""
FILTER="""                if(actor_steps&&pass->bytes&&pass->mips>1&&!pass->alpha&&
                   !(paint&&paint->trim[3])&&actor_base_layer(surfaces(m)+k-1)){
                    if(pass!=&dressed)dressed=*pass;
                    dressed.flags=(uint8_t)(128u|actor_steps);
                    pass=&dressed;
                }
"""


def candidate(header,video):
    # Recreate the original private comparison. Only this pilot combines
    # both material kinds under one flag range. The client separates them.
    h=sub(header,'static inline unsigned texture_filter(',BASE_LAYER+'static inline unsigned texture_filter(')
    h=sub(h,'kind==MEDIA_WORLD&&s->flags>128','(kind==MEDIA_WORLD||kind==MEDIA_ACTOR)&&s->flags>128')
    v=sub(video,'    unsigned active_span=0,span_base=0;',SUPPORT+'    unsigned active_span=0,span_base=0;')
    patch=FILTER
    v='unsigned actor_mode;\n'+v
    patch=sub(patch,'if(actor_steps&&','if(actor_mode&&actor_steps&&')
    patch=sub(patch,'                    dressed.flags=', '                    if(actor_mode==2)dressed.mips=1;\n                    else dressed.flags=')
    mark='                if(shell)extra|=2;if(edge)extra|=4;'
    return h,sub(v,mark,patch+mark)


def prepare(work,folder):
    stats=audit()
    with (folder/'actor-sampler.json').open('x') as out:json.dump(stats,out,indent=2)
    h=work/'near_texture.h'
    v=work/'video.c'
    head,video=candidate(h.read_text(),v.read_text())
    h.write_text(head)
    shutil.copyfile(h,folder/h.name)
    v.write_text(video)
    f=work/'scene_replay.inc'
    t=sub(f.read_text(),'static bool capture=false;', 'static bool capture=true;')
    t=sub(t,'if(hit(X)){capture=false;selected=(selected+1)%(sizeof recorded_views/sizeof recorded_views[0]);loaded=false;control=0;}',
          '''if(hit(X)){
        actor_mode=(actor_mode+1)%4;
        if(!actor_mode){selected=(selected+1)%(sizeof recorded_views/sizeof recorded_views[0]);loaded=false;}
    }''')
    t=sub(t,'if(capture)inspect_frame(20+selected);','if(capture)inspect_frame(20+selected*4+actor_mode);')
    f.write_text('extern "C" unsigned actor_mode;\n'+t)


def samples():
    return [ORIGIN/f'field-{k:04d}.bin' for _,start,n in TRACKS for k in range(start,start+n)]


def verify(name):
    meta=read(LAB/name/'build.json')
    check(meta.get('actor_sampler') and meta['deferred_readback'] and read(LAB/name/'actor-sampler.json')==audit()
          and meta['samples']==[dict(file=str(p),sha256=digest(p)) for p in samples()],'Different actor inputs')
    return meta

def analyze(tag):
    folder=COLD/tag
    entry=read(folder/'track-images.json')
    meta=verify(entry['name'])
    complete(folder,meta['disc'])
    check(len(entry['images'])==4*len(meta['samples']),'Incomplete camera sweep')
    seq=0
    for i,s in enumerate(entry['images']):
        h=read((folder/s).with_suffix('.json'))
        check(h['inspection']==20+i and h['frame']>seq,'Unmatched inspection')
        seq=h['frame']
    groups=[]
    index=0
    for group,start,count in TRACKS:
        rows=[]
        prev=None
        for j in range(count):
            files=entry['images'][index*4:index*4+4]
            original,trial,base,repeat=[get(folder/f) for f in files]
            check(np.array_equal(trial,repeat),'Unstable revised texture')
            old=original-base
            new=trial-base
            a,b=np.abs(old),np.abs(new)
            peak=a.max(axis=2)
            current=b.max(axis=2)
            row=dict(index=index,source=meta['samples'][index]['file'],files=files,
                     original=int(a.sum()),trial=int(b.sum()),changed=int(np.any(trial!=original,axis=2).sum()),
                     better=int((current<peak).sum()),worse=int((current>peak).sum()),
                     max_extra=int((current-peak).max()))
            if prev is not None:
                row.update(original_motion=int(np.abs(old-prev[0]).sum()),trial_motion=int(np.abs(new-prev[1]).sum()),
                           original_large=int((np.abs(old-prev[0]).max(axis=2)>16).sum()),
                           trial_large=int((np.abs(new-prev[1]).max(axis=2)>16).sum()))
            prev=(old,new)
            rows.append(row)
            index+=1
        fields='original trial changed better worse original_motion trial_motion original_large trial_large'.split()
        stats={k:sum(r.get(k,0) for r in rows) for k in fields}
        stats['max_extra']=max(r['max_extra'] for r in rows)
        print(group,stats)
        groups.append(dict(name=group,views=rows,totals=stats))
    return dict(capture=tag,scope='Xbox sampler relative to forced base on the same admitted layers. Intervals between recorded poses are about 0.75 seconds.',groups=groups)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['audit','build','capture','report'])
    p.add_argument('tag',nargs='?')
    a=p.parse_args()
    if a.action=='audit':print(audit())
    if a.action=='build':
        from scene_disc import compare
        compare(a.tag,samples(),profile=True,media=LAB/'compact69/xbox/dist/EQOA/data',readback=True,actor_sampler=True)
    if a.action=='capture':
        from near_track import capture_series
        capture_series(a.tag,verify(a.tag))
    if a.action=='report':
        proof=analyze(a.tag)
        with (COLD/a.tag/'actor-images.json').open('x') as f:json.dump(proof,f,indent=2)
