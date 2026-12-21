"""Build an isolated render inspection disc for identical old and new cameras."""
import argparse,hashlib,json,math,re
from pathlib import Path
from scene_disc import compare,LAB

def restore_05a(work):
    # Read from the original private bench build. Only restore source into
    # the newly allocated fixture directory supplied by build.build.
    expected=json.loads((LAB/'fix05a/records/client.json').read_text())['sources']
    for name in ['video.c','actors.cpp','region.cpp','scenery.inc','actor_spans.h',
                 'occlusion.hpp','gpu_setup.inc','sight.hpp','media.h','connection.inc','frame_history.hpp','sky.cpp']:
        archive='previous06' if name in ('connection.inc','frame_history.hpp') else 'bench05a'
        raw=(LAB/archive/name).read_bytes().replace(b'\r\n',b'\n').removeprefix(b'#define PROFILE_RENDER\n')
        for data in [raw,raw.replace(b'\n',b'\r\n')]:
            if hashlib.sha256(data).hexdigest()==expected['xbox/src/'+name]:
                (work/name).write_bytes(data)
                break
        else:raise ValueError('Archived renderer hash mismatch for '+name)

def write_cameras(h,points):
    def vector(v):
        if len(v)!=3 or not all(math.isfinite(q) for q in v):raise ValueError(v)
        return ','.join(f'{q:.9e}f' for q in v)
    h.write('struct Inspection {unsigned world;float eye[3],dir[3];};\nstatic const Inspection inspection[]={\n')
    for p in points:
        if p['world'] not in range(6) or max(map(abs,p['direction']))==0:raise ValueError(p)
        h.write('{%d,{%s},{%s}},\n'%(p['world'],vector(p['eye']),vector(p['direction'])))
    h.write('};\n')

def viewpoints(sweep):
    # World 1 zone 8, placement 197. Surface 0x17522b3d has U in
    # [-2.335,3.335] and V in [-2.049,3.204]. World 0 zone 76,
    # placement 1888, surface 0x537dff90 has U in [-.1084,1.123].
    def shot(world,label,eye,aim):
        return dict(file=label,world=world,eye=eye,direction=[q-p for p,q in zip(eye,aim)])
    rock=[7200.03,30.4,4700.1]
    top=[9804.42,67.96,14918.21]
    points=[shot(1,'Rathe south',[7200.5,31,4705.5],rock),
            shot(1,'Rathe west',[7194.7,31.75,4700.1],rock),
            shot(1,'Rathe above',[7201.6,35.2,4703.25],rock),
            shot(1,'Rathe east',[7205.8,31.6,4699.1],rock),
            shot(0,'Tunaria east',[9806.9,68.3,14918.7],top),
            shot(0,'Tunaria front',[9803.5,68.6,14921.15],top),
            shot(0,'Tunaria back',[9804.8,68.8,14915.0],top)]
    views=json.loads(sweep.read_text())['views']
    for i in [426,734,62,1,3,987,1002]:
        p=views[i//4]
        d=[[1,-.23,0],[0,-.23,1],[-1,-.23,0],[0,-.23,-1]][i%4]
        points.append(dict(file=f'Survey {i}',world=p['world'],eye=p['eye'],direction=d))
    return points

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('--media',type=Path,required=True)
    parser.add_argument('--cameras',type=Path,default=LAB/'cams86.json')
    parser.add_argument('--legacy',action='store_true')
    args=parser.parse_args()
    if not re.fullmatch('[a-z][a-z0-9-]+',args.name):parser.error('Use a fresh short name')
    compare(args.name,[],False,args.media,inspection=viewpoints(args.cameras),legacy=args.legacy)
