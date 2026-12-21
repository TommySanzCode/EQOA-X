"""Compare the tint sent to the Xbox sky dome to VIScene::SetupTimeOfDaySky."""
from collections import Counter
from pathlib import Path
from struct import unpack_from as u
import argparse
import json
from check_sky import SkyEE, SCENE, BLEND, grid, steps, Word, BASE, bits, real
from verify_release import check
from report_graphics import RUNS, BUILDS, complete, read

class SkyTint(SkyEE):
    def __init__(self):
        super().__init__()
        self.words.update({pc:Word.unpack_from(self.image,pc-BASE)[0] for pc in range(0x885528,0x885a70,4)})
        self.run(0x882c60,SCENE)
        self.run(0x8aaa98,SCENE+4)

    def service(self,pc,r,f):
        # The measured overcast fraction is the input. Stop at the renderer
        # boundary. SetSkyColor keeps each sky layer's existing alpha.
        if pc==0x835048:
            check(r[4]==SCENE+0x640,'Unexpected overcast query')
            f[0]=bits(self.storm)
        elif pc==0x834440:
            check(r[4]==SCENE+0x640 and r[5]==SCENE and self.rgb is None,'Unexpected SetSkyColor')
            self.rgb=tuple(self.mem[r[6]:r[6]+3])
        elif pc==0x835158:self.lava=real(f[12])
        else:super().service(pc,r,f)

    def tint(self,at,hour,storm):
        blend,_=steps(self,at)
        self.storm=storm
        self.rgb=self.lava=None
        self.store(SCENE+0x1fe0,bits(hour))
        self.run(0x885528,SCENE,BLEND)
        check(self.rgb is not None and self.lava is not None,'Missing output')
        return self.rgb,self.lava,blend[max(range(4),key=lambda i:blend[4+i])]

def compare(folder):
    folder=folder.resolve(strict=True)
    check(folder.is_relative_to(RUNS) and folder.name.startswith('boot-'),'Private completed recording required')
    pack=read(folder.parents[1]/(Path(read(folder/'status.json')['disc']).stem+'-pack.json'))
    complete(folder,pack['disc'])
    m=SkyTint()
    world=-1
    counts=Counter()
    results=[]
    max_error={}
    for f in sorted(folder.glob('field-*.bin')):
        b=f.read_bytes()
        magic,n,serial,_,w,_=u('<6I',b)
        check(len(b)==n==22808 and magic==0x31464358 and serial==u('<I',b,n-4)[0] and w<=6,'Invalid scene')
        if w!=world:
            grid(m,(BUILDS/f'Build-05/EQOA/data/w{w}.grid').read_bytes())
            world=w
        hour=u('<f',b,504)[0]
        storm=u('<f',b,496)[0]
        rgb,lava,profile=m.tint(u('<3f',b,216),hour,storm)
        color=tuple(reversed(u('<3B',b,544)))
        rain,snow,stars,volcano=u('<4f',b,480)
        sand,whiteout=u('<2f',b,516)
        region=u('<I',b,548)[0]
        error=max(abs(x-y) for x,y in zip(color,rgb))
        # The older recorder has no separate regional flag. Record the
        # observed precipitation only. Some storm overrides can affect fog.
        kind='precipitation' if max(rain,snow,sand,whiteout)>0 else 'overcast' if storm else 'clear'
        counts[kind]+=1
        counts[kind+'_exact']+=int(error==0)
        max_error[kind]=max(max_error.get(kind,0),error)
        counts['profile_diff']+=int(region!=profile)
        counts['lava_diff']+=int(abs(volcano-lava)>1.e-5)
        results.append(dict(sample=f.name,world=w,profile=region,ee_profile=profile,hour=hour,
                            storm=storm,kind=kind,ee=rgb,xbox=color,delta=error))
    check(results,'No recorded views')
    return dict(capture=folder.name,counts=dict(counts),worst=max_error,views=results)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--out',type=Path)
    arg=p.parse_args()
    result=compare(arg.folder)
    print(result['capture'],result['counts'],result['worst'])
    if arg.out:
        with arg.out.open('x') as f:json.dump(result,f,indent=2)
