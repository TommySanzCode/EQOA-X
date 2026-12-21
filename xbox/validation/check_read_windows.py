"""Compare load windows on the same recorded routes and regional camera survey."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
from check_stream import LAB, compiler, sha, require, BUILD05
from check_walking import ENV
from reviewed import checked_06d


def audit(exe,mode,path,gap,capacity):
    output=exe.with_suffix('.bin')
    data=subprocess.check_output([exe,mode,path,output],env=ENV,cwd=BUILD05.parent,timeout=280)
    actual=hashlib.sha256()
    sequence=hashlib.sha256()
    calls=Counter()
    sizes=Counter()
    first=left=count=parts=length=transfer=longest=holes=draws=merged=0
    for line in data.splitlines():
        tag,*fields=line.split()
        view,off,n=map(int,fields[:3])
        if tag==b'R':
            require(not left and n>0,'Overwrite of an active window')
            first=off
            cursor=first
            seq=view
            left=n
            whole=n
            count+=1
            group=useful=extra=0
            calls[seq]+=1
            transfer+=n
            sizes[seq]+=n
        elif tag==b'M':
            padding=off-cursor
            require(view==seq and 0<=padding<=gap and n and padding+n<=left and
                    (group or not padding),'Unordered or truncated delivery')
            useful+=n
            group+=1
            extra+=padding
            holes+=bool(padding)
            parts+=1
            length+=n
            left-=padding+n
            if group>1:
                require(whole<=capacity and 3*extra<=useful,'Oversized read or gap')
                merged+=group==2
            cursor=off+n
            longest=max(longest,group)
            actual.update(line+b'\n')
        elif tag==b'D':
            draws+=1
            sequence.update(line+b'\n')
        else:raise ValueError(line[:100])
    require(not left and parts and draws and sum(calls.values())==count,'Incomplete trace')
    return dict(draws=draws,models=parts,payload=length,bytes=transfer,reads=count,
                peak=max(calls.values()),groups=merged,holes=holes,longest=longest,
                consumed=actual.hexdigest(),order=sequence.hexdigest(),result=sha(output)),calls,sizes


def check(bins,mode,path):
    before,previous,old_sizes=audit(bins[0],mode,path,0,32768)
    after,current,sizes=audit(bins[1],mode,path,8192,65536)
    for k in ['draws','models','payload','consumed','order','result']:
        require(before[k]==after[k],'Changed '+k)
    require(previous.keys()==current.keys() and all(current[f]<=n for f,n in previous.items()),
            'Extra file calls within a frame')
    require(all(old_sizes[f]<=sizes[f] and 3*(sizes[f]-old_sizes[f])<=old_sizes[f]
                for f in previous),'Unexpected volume ratio')
    return dict(before=before,candidate=after,views_with_reads=len(previous),
                fewer_calls=sum(current[f]<n for f,n in previous.items()),
                saved=before['reads']-after['reads'],extra_bytes=after['bytes']-before['bytes'],
                read_delta_pct=round(100*(after['reads']/before['reads']-1),3),
                byte_delta_pct=round(100*(after['bytes']/before['bytes']-1),3))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--src',type=Path,default=LAB.parent.parent.parent/'src')
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('captures',nargs='+',type=Path)
    args=p.parse_args()
    if args.out.exists():raise FileExistsError(args.out)
    source=args.src.resolve(strict=True)
    base=checked_06d()
    views=json.loads((LAB/'all99/views.json').read_text())
    for k,h in views['index_hash'].items():
        require(sha(BUILD05/f'w{k}.idx')==h,'Unexpected world table')
    tests={}
    results=dict(sources={k:sha(source/k) for k in ('mesh_stream.hpp','region.cpp','media.cpp','disk.hpp')},tests=tests)
    def one(label,mode,path,n):
        change=check(bins,mode,path)
        change.update(views=n,input_sha256=sha(path))
        tests[label]=change
        print(label,n,change['saved'],change['read_delta_pct'],change['byte_delta_pct'],flush=True)
    with tempfile.TemporaryDirectory(dir=LAB) as tmp:
        work=Path(tmp)
        bins=[compiler(base,work/'before'),compiler(source,work/'after')]
        camera=work/'survey.bin'
        camera.write_bytes(b''.join(struct.pack('<I3f',v['world'],*v['eye']) for v in views['views']))
        one('survey','--survey',camera,4*len(views['views']))
        for folder in args.captures:
            require(folder.name.startswith('boot-') and folder.name not in tests,'Expected distinct captures')
            frames=work/'frames.bin'
            n=0
            with frames.open('wb') as out:
                for f in sorted(folder.glob('field-*.bin')):
                    raw=f.read_bytes()
                    require(len(raw)==22808,'Unexpected sample')
                    if struct.unpack_from('<I',raw,304)[0]:
                        out.write(raw);n+=1
            require(n>0,'No supported cameras')
            one(folder.name,'--surfaces',frames,2*n)
    with args.out.open('x') as out:json.dump(results,out,indent=2)


if __name__=='__main__':main()
