"""Separate the original sky calculation from the community server weather layer.

Use the interpreted profile and time tables, before quantization, to reconstruct
the base RGB. Build the actual host's fog functions from the pinned local Rust
source. Select the optional storm layer by the *ground* fog and distances,
independently of the three sky bytes being checked. Old scene samples preserve
the display hour but not the packet timestamp or the regional flag.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import os
from struct import pack,unpack,unpack_from as read,iter_unpack
import subprocess
from tempfile import TemporaryDirectory
from check_sky_tint import SkyTint,steps,grid,SCENE
from report_graphics import LAB,BUILDS,RUNS,complete,digest
from verify_release import check
def between(text,start,end):
    i=text.index(start)
    return text[i:text.index(end,i)]

XBOX=Path(__file__).resolve().parents[1]
REF=XBOX/'references/eqoa-rust-client-vanilla/crates'
MEDIA=BUILDS/'Build-05/EQOA/data'


def host(samples):
    # The sample, weather identifiers, fog look, night and fog coloring
    # come from the very same module the host includes in climate.rs.
    file=REF/'eqoa/src/weather_zones.rs'
    protocol=REF/'net/src/weather.rs'
    src=file.read_text(encoding='utf-8')
    defs=re.findall(r'^pub const (?:RAIN|SNOW|SAND|WHITEOUT): u8 = \d+;',protocol.read_text(encoding='utf-8'),re.M)
    check(len(defs)==4,'Missing weather keys')
    main="""use std::io::{self,Read,Write};
fn main(){
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes).unwrap();
    assert_eq!(bytes.len()%20,0);
    let mut out = Vec::new();
    for group in bytes.chunks_exact(20) {
        let x:Vec<f32> = group.chunks_exact(4)
            .map(|v| f32::from_le_bytes(v.try_into().unwrap())).collect();
        let q=Sample {rain:x[0],snow:x[1],sand:x[2],whiteout:x[3],wind:[0.,0.],seed:0,time_s:0.};
        let mut result=[0.;7];
        if let Some(f) = fog(&q,x[4]) {
            result=[f.near,f.far,f.color[0],f.color[1],f.color[2],f.look,f.sky];
        }
        for a in result {out.extend_from_slice(&a.to_le_bytes());}
    }
    io::stdout().write_all(&out).unwrap();
}"""
    code='mod wx {\n'+'\n'.join(defs)+'\n}\n'
    code+=between(src,'pub struct Sample {',"    /// Every weight")+'}\n'
    code+=between(src,'pub struct Fog {','/// A name plate')+'\n'+main
    with TemporaryDirectory(prefix='weather-',dir=LAB) as folder:
        path=Path(folder)/'fog.rs'
        path.write_text(code,encoding='utf-8')
        exe=path.with_suffix('.exe')
        env=dict(os.environ,RUSTUP_HOME=str(XBOX/'host/local/rustup'),PATH='C:/msys64/mingw64/bin;'+os.environ['PATH'])
        subprocess.run(['rustc','+stable-x86_64-pc-windows-gnu','--edition=2021','-O',path,'-o',exe],env=env,check=True,timeout=90)
        test=subprocess.run([exe],env=env,input=b''.join(samples),stdout=subprocess.PIPE,check=True,timeout=30)
    return list(iter_unpack('<7f',test.stdout)),dict(weather=digest(file),protocol=digest(protocol))


def f(x):
    return unpack('<f',pack('<f',x))[0]


def mix(a,b,t):
    return f(a+f(f(b-a)*t))


def rgb(values):
    return [int(f(f(min(1,max(0,c))*255)+.5)) for c in values]


def base(m,weights,hour,storm):
    # These are the PS2 tables in memory after the interpreted setup calls.
    profiles=[read('<6f',m.mem,SCENE+0x5c+k*40) for k in weights[:4]]
    p=[0.]*5
    for row,k in zip(profiles,weights[4:],strict=True):
        for j in range(5):p[j]=f(p[j]+f(row[j]*k))
    a=int(hour)
    left,right=[read('<27f',m.mem,SCENE+0x1ff4+i*108) for i in (a,(a+1)%24)]
    def at(j):return mix(left[j],right[j],hour-a)
    color=[f(mix(at(19+j),at(23+j),storm)*p[j+2]) for j in range(3)]
    return color,p[0],min(900.,p[1])


def audit(folder,control):
    folder=folder.resolve(strict=True)
    check(folder.is_relative_to(RUNS) and folder.name.startswith('boot-'),'Private recording required')
    status=json.loads((folder/'status.json').read_bytes())
    head=json.loads((folder.parents[1]/(Path(status['disc']).stem+'-pack.json')).read_bytes())
    complete(folder,head['disc'])
    prior=json.loads(control.read_bytes())
    paths=sorted(folder.glob('field-*.bin'))
    check(prior['capture']==folder.name and len(paths)==len(prior['views'])>0,'Wrong sky reference')
    samples=[]
    for p in paths:
        b=p.read_bytes()
        check(len(b)==22808 and read('<II',b)==(0x31464358,22808) and
              read('<I',b,8)==read('<I',b,len(b)-4),'Damaged sample')
        samples.append(b[480:488]+b[516:524]+b[504:508])
    zone,hashes=host(samples)
    m=SkyTint()
    counts=Counter()
    results=[]
    world=-1
    for path,old,g in zip(paths,prior['views'],zone,strict=True):
        b=path.read_bytes()
        w=read('<I',b,16)[0]
        if w!=world:
            grid(m,(MEDIA/f'w{w}.grid').read_bytes())
            world=w
        storm,hour,flash,roof=[read('<f',b,i)[0] for i in (496,504,508,536)]
        sky=list(reversed(read('<3B',b,544)))
        check(old['sample']==path.name and old['world']==w and old['hour']==hour and old['storm']==storm
              and old['xbox']==sky,'Changed frame data')
        weights,_=steps(m,read('<3f',b,216))
        base_rgb,n,d=base(m,weights,hour,storm)
        unmodified=rgb(base_rgb)
        counts['base_vs_ee']+=int(unmodified==old['ee'])
        fog=read('<3f',b,460)
        near,far=read('<ff',b,472)
        look=g[5]
        # Infer local weather from fog ranges only. A local fog also changes
        # the ground color. Never use the observed sky tint to choose a path.
        local_far=min(d,mix(d,f(g[1]*f(1+f(3*roof))),look))
        local_near=min(mix(n,mix(g[0],max(6,g[0]),roof),look),f(local_far-f(.1)))
        submerged=read('<I',b,552)[0]!=0
        local_error=max(abs(near-local_near),abs(far-local_far))
        normal_error=max(abs(near-n),abs(far-d))
        local=bool(look>0 and not submerged and local_error<.003 and local_error<normal_error)
        top=f(min(g[6],look)*f(1-flash)) if local else 0.
        tint=rgb([mix(x,y,top) for x,y in zip(base_rgb,g[2:5],strict=True)])
        # Eliminate the missing packet hour from the second check. Both
        # layers blend the same unquantized base and storm color, but the
        # horizon gets look and the overhead dome gets min(look,sky).
        # The lightning term cancels. This check never consumes sky bytes.
        fraction=min(1.,g[6]/look) if local else 0.
        predicted=rgb([mix(x,y,f(fraction)) for x,y in zip(base_rgb,fog,strict=True)])
        counts['range_and_fog_exact']+=int(predicted==sky)
        counts['range_and_fog_explained']+=int(old['delta']>0 and predicted==sky and top>0)
        counts['frames']+=1
        counts['submerged']+=submerged
        counts['local']+=local
        counts['top']+=top>0
        counts['exact']+=int(tint==sky)
        counts['shifted']+=int(old['delta']>0)
        counts['explained']+=int(tint==sky and old['delta']>0 and local and top>0)
        if top or old['delta'] or tint!=sky or unmodified!=old['ee']:
            ground=[mix(x,y,f(look*f(1-flash))) for x,y in zip(base_rgb,g[2:5],strict=True)]
            results.append(dict(file=path.name,world=w,hour=hour,look=look,top=top,local=local,
                fog_delta=max(abs(x-y) for x,y in zip(ground,fog,strict=True)),
                range_delta=local_error,base=unmodified,ee=old['ee'],observed=sky,computed=tint,from_fog=predicted))
    return dict(capture=folder.name,control=digest(control),sources=hashes,counts=dict(counts),
                scope='Replayed host math with the scene hour. Regional flag inferred from ground range. '
                      'Second predictor also uses recorded ground color to cancel the missing server timestamp. '
                      'This does not recover the exact time of a packet or validate precipitation pixels.',
                samples=results)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('control',type=Path)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    result=audit(args.folder,args.control)
    print(result['counts'])
    bad=[r for r in result['samples'] if r['observed']!=r['from_fog'] or r['base']!=r['ee']]
    for row in bad[:2]:print(row)
    if args.out:
        if args.out.exists():check(json.loads(args.out.read_bytes())==result,'Previous result changed')
        else:
            with args.out.open('x') as stream:json.dump(result,stream,indent=2)
