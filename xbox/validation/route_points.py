"""Pick repeatable, supported feet for the local online play tests, using the desktop collision build."""
from pathlib import Path
import argparse
import json
import math
import os
import re
import sqlite3
import struct
import subprocess
from host_run import directory

HERE=Path(__file__).resolve().parent
DATA=HERE.parent/'dist/EQOA'
WALK=HERE/'runs/walk.exe'
ROUTES=[(0,13),(0,37),(1,13),(1,9),(2,32),(2,22),(3,0),(3,1),(4,0),(4,1),(5,0),(5,5)]
NAMES=['Tunaria','Rathe','Odus','Lavastorm','Plane of Sky','Secrets']

def zones(world):
    with (DATA/('data/w%d.idx'%world)).open('rb') as f:
        magic,w,n,sz,*_=struct.unpack('<4s7I',f.read(32))
        if w!=world or magic!=b'XW04' or not 0<n<=256:raise ValueError('Unknown index')
        f.seek(32+sz)
        for z in range(n):
            *bounds,at,size,tree,rooms,terrain,count=struct.unpack('<6f6I',f.read(48))
            yield dict(world=w,zone=z,bounds=bounds,offset=at,size=size,tree=tree,rooms=rooms,
                       terrain=terrain,props=count-terrain,used=size+(count-terrain)*24)

def check(w,z,at):
    env=dict(os.environ,PATH='C:/msys64/mingw64/bin;'+os.environ['PATH'])
    r=subprocess.run([WALK,str(w),*map(str,at)],cwd=DATA,env=env,capture_output=True,text=True,timeout=20)
    if r.returncode or not r.stdout.startswith('zone %d '%z):return
    frames=re.findall(r'frame (\d+) ok 1 pos ([-.\d]+) ([-.\d]+) ([-.\d]+) .*?failed 0',r.stdout)
    if len(frames)<10:return
    end=list(map(float,frames[-1][1:]))
    start=list(map(float,frames[-7][1:]))
    if math.dist(start,end)<.75 or abs(start[1]-at[1])>4:return
    return dict(world=w,zone=z,feet=start,walk=end,draws=int(r.stdout.split('geometry submissions ')[1].split()[0]))

def choose(root,out):
    from scipy.spatial import cKDTree
    import numpy as np
    db=sqlite3.connect((directory(root)/'save/world.db').as_uri()+'?mode=ro',uri=True)
    points=[]
    for w,z in ROUTES:
        b=list(zones(w))[z]['bounds']
        coords=np.array(db.execute('select distinct x_coord,y_coord,z_coord from npcs where world=? and x_coord between ? and ? and z_coord between ? and ? and y_coord between ? and ? order by x_coord,y_coord,z_coord',
            (w,b[0]+4,b[3]-4,b[2]+4,b[5]-4,b[1],b[4])).fetchall())
        nearby=cKDTree(coords).query_ball_point(coords,r=65,return_length=True)
        order=np.argsort(-nearby,kind='stable')
        dense=(w,z) in [(0,37),(1,9),(2,22),(3,1),(4,1),(5,0)]
        if not dense:order=np.argsort(abs(nearby-8),kind='stable')
        if (w,z)==(0,13):
            points.append(check(w,z,[13059.32324,54.399433,4289.5918]))
            continue
        options=[]
        for i in order[:130]:
            x,y,k=coords[i]
            if (w==4 and y<100) or (w==3 and y<5):continue
            match=check(w,z,[x-3.5,y+.9,k-.5])
            if match and match['draws']>=12:
                match.update(nearby=int(nearby[i]))
                options.append(match)
                if len(options)>=5:break
        if not options:raise ValueError((w,z,'no suitable approach'))
        selected=sorted(options,key=lambda p:p['draws'],reverse=dense)[0 if dense else len(options)//2]
        print(selected,flush=True)
        points.append(selected)
    if not all(points):raise ValueError('Missing route')
    with out.open('x') as fp:json.dump(points,fp,indent=2)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    choose(a.root.resolve(),a.out)
