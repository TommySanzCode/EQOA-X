"""Verify ordered world reads and actual consumed geometry on identical recorded routes.

Builds two temporary desktop programs from the reviewed 06b client and the
candidate. Does not alter the reviewed files, media or original capture.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from reviewed import HERE, XBOX, checked_06b, sha
from check_walking import TOOLS, ENV
from check_wrap import BUILD05, require

LAB = HERE/'runs/boot-focus'
CPP = r'''
extern "C" unsigned stream_view;
static bool measured(unsigned kind,unsigned at,void *to,unsigned n){
    bool ok=geometry[kind].read(at,to,n);
    if(kind==MEDIA_WORLD)printf("R %u %u %u\n",stream_view,at,n);
    return ok;
}
'''
CONSUMED = r'''
    if(kind==MEDIA_WORLD){
        unsigned hash=2166136261u;
        for(unsigned k=0;k<n;++k)hash=(hash^bytes[start+k])*16777619u;
        printf("M %u %u %u %u\n",stream_view,at,n,hash);
    }
'''

def compiler(src,work,instrument=None,wall=None):
    work.mkdir()
    for item in src.iterdir():
        if item.is_file():shutil.copyfile(item,work/item.name)
    if wall is not None:shutil.copyfile(wall,work/'occlusion.hpp')
    f=work/'media.cpp'
    t=f.read_text()
    require(t.count('geometry[kind].read(at,bytes+start,n)')==1,'Changed direct read')
    t=t.replace('geometry[kind].read(at,bytes+start,n)','measured(kind,at,bytes+start,n)')
    if (work/'mesh_stream.hpp').exists():
        require(t.count('geometry[MEDIA_WORLD].read(at,dest,n)')==1,'Changed stream read')
        t=t.replace('geometry[MEDIA_WORLD].read(at,dest,n)','measured(MEDIA_WORLD,at,dest,n)')
    mark='static const Mesh *lookup('
    finish='    auto *m=reinterpret_cast<Mesh*>(bytes+start);'
    require(t.count(mark)==t.count(finish)==1,'Changed cache')
    f.write_text(t.replace(mark,CPP+mark).replace(finish,CONSUMED+finish))
    harness=HERE/'walk_test.cpp' if instrument is None else instrument(work)
    exe=work/'stream.exe'
    cmd=[TOOLS/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off','-DNOMINMAX',
         '-DWIN32_LEAN_AND_MEAN','-DTEST_SURFACE_TRACE','-DTEST_STREAM_PROOF','-I',HERE,
         '-I',work,'-I',XBOX/'input','-I',XBOX.parent/'reverse_engineering/native_prototype/zone_walk_link',
         '-I',XBOX.parent/'include',harness,work/'region.cpp',work/'media.cpp',
         work/'walk_bridge.cpp',work/'sky.cpp','-o',exe]
    subprocess.run(cmd,env=ENV,check=True,timeout=180)
    return exe

def measure(exe,mode,path):
    output=exe.with_suffix('.bin')
    proc=subprocess.run([exe,mode,path,output],env=ENV,cwd=BUILD05.parent,
                        stdout=subprocess.PIPE,check=True,timeout=240)
    calls=Counter()
    actual=bytearray()
    sequence=bytearray()
    draws=parts=total=count=merged=longest=0
    left=0
    for line in proc.stdout.splitlines():
        tag,*nums=line.split()
        values=list(map(int,nums))
        view,off,n=values[:3]
        if tag==b'R':
            require(not left and n>0,'New read before consumption')
            seq=view
            at=off
            left=n
            group=0
            total+=n
            calls[seq]+=1
            count+=1
        elif tag==b'M':
            require(left>=n and seq==view and at==off,'Unexpected range, gap or reordering')
            parts+=1
            group+=1
            if group>1:require(n+at-origin<=32768,'Oversized group')
            else:origin=at
            longest=max(longest,group)
            left-=n
            at+=n
            if not left and group>1:merged+=1
            actual.extend(line+b'\n')
        elif tag==b'D':
            draws+=1
            sequence.extend(line+b'\n')
        else:raise ValueError(line[:128])
    require(not left and parts and draws,'Truncated or empty run')
    frames=sorted(calls.values(),reverse=True)
    values=dict(draws=draws,meshes=parts,bytes=total,reads=count,groups=merged,longest=longest,
                peak=frames[0],top_ten=frames[:10],consumed=hashlib.sha256(actual).hexdigest(),
                order=hashlib.sha256(sequence).hexdigest(),result=sha(output))
    return values,calls

def check(bins,mode,path):
    a,old=measure(bins[0],mode,path)
    b,new=measure(bins[1],mode,path)
    for key in ('bytes','meshes','draws','consumed','order','result'):
        require(a[key]==b[key],'Different '+key)
    require(a['reads']==a['meshes'] and not a['groups'],'Unexpected reference')
    require(old.keys()==new.keys() and all(new[k]<=v for k,v in old.items()),'Extra reads')
    require(b['reads']<a['reads'],'No savings')
    return dict(reference=a,candidate=b,saved=a['reads']-b['reads'],
                reduction=round(100*(1-b['reads']/a['reads']),3),
                improved_views=sum(new[k]<v for k,v in old.items()),views_with_reads=len(old))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('capture',type=Path,nargs='+')
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--src',type=Path,default=XBOX/'src')
    p.add_argument('--same-walls',action='store_true',
                   help='Use the same visibility masks on both sides to isolate read grouping')
    a=p.parse_args()
    if a.out.exists():raise FileExistsError(a.out)
    src=a.src.resolve(strict=True)
    all_views=json.loads((LAB/'all99/views.json').read_text())
    for k,h in all_views['index_hash'].items():
        require(sha(BUILD05/f'w{k}.idx')==h,'World table changed')
    result={'source':{name:sha(src/name) for name in ('media.cpp','region.cpp','media.h','mesh_stream.hpp')}}
    with tempfile.TemporaryDirectory(dir=LAB) as tmp:
        path=Path(tmp)
        wall=src/'occlusion.hpp' if a.same_walls else None
        if wall:result['shared_visibility_sha256']=sha(wall)
        bins=[compiler(checked_06b(),path/'ref',wall=wall),compiler(src,path/'candidate')]
        cameras=path/'views.bin'
        cameras.write_bytes(b''.join(struct.pack('<I3f',v['world'],*v['eye']) for v in all_views['views']))
        result['survey']=check(bins,'--survey',cameras)
        result['survey'].update(views=4*len(all_views['views']),input_sha256=sha(cameras))
        print('survey',result['survey']['reduction'],flush=True)
        for cap in a.capture:
            require(cap.name.startswith('boot-') and cap.name not in result,'Expected distinct captures')
            frames=path/'frames.bin'
            samples=skipped=0
            with frames.open('wb') as out:
                for f in sorted(cap.glob('field-*.bin')):
                    data=f.read_bytes()
                    require(len(data)==22808,'Bad recording')
                    if not struct.unpack_from('<I',data,304)[0]:
                        skipped+=1
                        continue
                    out.write(data)
                    samples+=1
            require(samples>0,'Empty capture')
            result[cap.name]=check(bins,'--surfaces',frames)
            result[cap.name].update(samples=samples,views=2*samples,skipped=skipped,input_sha256=sha(frames))
            print(cap.name,samples,result[cap.name]['reduction'],flush=True)
    with a.out.open('x') as f:json.dump(result,f,indent=2)

if __name__=='__main__':main()
