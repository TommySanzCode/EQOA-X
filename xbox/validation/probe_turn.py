"""Rebuild one camera turn between two samples. Count reads, submitted and occluded meshes.

Intermediate poses are reconstructed, not additional Xbox captures. Compiles the
same selection, cache and camera code on the desktop. No changes to game data.
"""
import argparse
import math
from pathlib import Path
import struct
import json
import tempfile
import subprocess

from check_stream import LAB, HERE, BUILD05, ENV, require, compiler, sha
from reviewed import checked_06c

def instrument(work):
    # Add probes only to the independent copy.
    f=work/'region.cpp'
    s=f.read_text()
    require(s.count('    flush_world(queued);\n#ifdef XBOX')==1,'Unexpected world submit')
    f.write_text('extern "C" unsigned stream_view;\n'+s.replace('    flush_world(queued);\n#ifdef XBOX',
        '''    if(queued){
        printf("V %u %d %d %d %u %u %u\\n",stream_view,z,room,int(outside),queued,covers.count,active_count);
        for(unsigned i=0;i<queued;i++){
            const auto &m=pending[i].model;
            printf("P %u %u %u %d %d\\n",stream_view,m.at,m.bytes,int(visible_model(pending[i])),int(m.cached()!=nullptr));
        }
    }
    flush_world(queued);
#ifdef XBOX'''))
    # Identify the first mask that covers each rejected model. Keep the
    # production order. Do not double-count the actual submission pass.
    m=work/'occlusion.hpp'
    t=m.read_text()
    if 'if(masks[k].hides(box))return true;' in t:
        t=t.replace('struct Cover {','struct Cover {\n    unsigned owner,triangle;')
        t=t.replace('Cover masks[capacity];','Cover masks[capacity];\n    unsigned owner,triangle;\n    mutable unsigned hidden_id;')
        t=t.replace('if(masks[k].hides(box))return true;',
                    'if(masks[k].hides(box)){hidden_id=k;return true;}')
        t=t.replace('masks[count]=c;', 'masks[count]=c;masks[count].owner=owner;masks[count].triangle=triangle;')
        t=t.replace('masks[smallest]=c;', 'masks[smallest]=c;masks[smallest].owner=owner;masks[smallest].triangle=triangle;')
        t=t.replace('                Face f;', '                owner=p.offset;triangle=k;Face f;')
        m.write_text(t)
        f.write_text(f.read_text().replace('            const auto &m=pending[i].model;',
           '''            const auto &m=pending[i].model;
            if(!visible_model(pending[i])){
                const auto &mask=covers.masks[covers.hidden_id];
                printf("H %u %u %u %u %u %u %u\\n",stream_view,m.at,mask.owner,mask.triangle,
                       mask.n,unsigned(mask.area),unsigned(mask.far_z*1000));
            }'''))
    # Rebuild the camera at interpolated samples and return the resulting
    # unmodified RwlFrame fields to the replay generator.
    g=work/'measure_surfaces.inc'
    t=(HERE/g.name).read_text()
    anchor='        camera_range(&v,h[4]);'
    require(t.count(anchor)==1,'Changed camera API')
    t=t.replace(anchor,'''        if(h[3]==0x55435456){
            float origin[3],direction[3];
            memcpy(origin,v.camera_origin,12);
            memcpy(direction,v.camera_direction,12);
            camera_look(&v,origin,direction,0);
        }
        camera_range(&v,h[4]);
        memcpy(raw+24,&v,304);
        h[3]=0;
        memcpy(raw+12,h+3,4);
        assert(fwrite(raw,sizeof raw,1,out)==1);''')
    g.write_text(t[:t.index('        long pos=ftell(out);')]+'    }\n'+t[t.index('    assert(!ferror(in)'):])
    harness=work/'walk_turn.cpp'
    harness.write_bytes((HERE/'walk_test.cpp').read_bytes())
    return harness

def samples(folder,start,until,steps):
    require(start<until and steps>1,'Two or more adjacent samples required')
    prev=None
    for i in range(start,until+1):
        raw=(folder/('field-%04d.bin'%i)).read_bytes()
        require(len(raw)==22808 and struct.unpack_from('<I',raw,304)[0],'Unsupported view')
        x,y,z,dx,dy,dz,px,py,pz=struct.unpack_from('<9f',raw,216)
        yaw=math.atan2(dz,dx)
        pitch=math.asin(max(-1.,min(1.,dy)))
        d=math.hypot(x-px,z-pz)
        current=(px,py,pz,y-py,d,yaw,pitch)
        if prev is not None:
            require(abs(math.dist(prev[:3],current[:3]))<15,'Discontinuous walk')
            for step in range(1,steps):
                f=step/steps
                a,b,c,h,r,theta,phi=[v+(w-v)*f for v,w in zip(prev,current)]
                theta=prev[5]+math.remainder(yaw-prev[5],2*math.pi)*f
                p=math.cos(theta)
                q=math.sin(theta)
                block=bytearray(last)
                struct.pack_into('<I',block,12,0x55435456)
                struct.pack_into('<9f',block,216,a-r*p,b+h,c-r*q,math.cos(phi)*p,math.sin(phi),
                                 math.cos(phi)*q,a,b,c)
                yield i-1+f,block
        yield i,raw
        prev=current
        last=raw

def run(exe,folder,start,until,steps,path,save=None):
    raw=list(samples(folder,start,until,steps))
    views=path/'in.bin'
    frames=path/'out.bin'
    views.write_bytes(b''.join(bytes(s) for _,s in raw))
    result=subprocess.run([exe,'--surfaces',views,frames],env=ENV,cwd=BUILD05.parent,
                          stdout=subprocess.PIPE,check=True,timeout=180)
    seq=[dict(number=i+1,sample=t,reads=[],queued=[],draws=[],consumed=[],hidden=[]) for i,(t,_) in enumerate(raw)]
    for line in result.stdout.splitlines():
        kind,*values=line.split()
        view,*items=map(int,values)
        row=seq[view-1]
        if kind==b'V':
            zone,room,outside,total,masks,active=items
            row.update(zone=zone,room=room,outside=outside,total=total,masks=masks,active=active)
        else:
            key={b'H':'hidden',b'P':'queued',b'D':'draws',b'M':'consumed',b'R':'reads'}[kind]
            row[key].append(items)
    buf=frames.read_bytes()
    require(len(buf)==len(seq)*22808,'Missing frames')
    if save:save.mkdir()
    for i,row in enumerate(seq):
        block=bytearray(buf[22808*i:22808*(i+1)])
        struct.pack_into('<I',block,12,struct.unpack_from('<I',raw[i][1],12)[0] if float(row['sample']).is_integer()
                         else struct.unpack_from('<I',raw[(i//steps)*steps][1],12)[0])
        row['eye']=struct.unpack_from('<3f',block,216)
        row['yaw']=math.atan2(struct.unpack_from('<f',block,236)[0],struct.unpack_from('<f',block,228)[0])
        row['range']=struct.unpack_from('<f',block,476)[0]
        if save:(save/('field-%04d.bin'%row['number'])).write_bytes(block)
        require(len(row['queued'])==row.get('total',0) and
                sum(p[2] for p in row['queued'])==len(row['draws']),'Draw count mismatch')
    return dict(capture=folder.name,source=sha(views),steps=steps,views=seq)


def display(data):
    print('view sample yaw zone room outdoor masks queued hidden drawn new reads KiB')
    for v in data['views']:
        q=v['queued']
        print(v['number'],round(v['sample'],2),round(v['yaw'],3),v['zone'],v['room'],v['outside'],v['masks'],
              len(q),sum(1-p[2] for p in q),len(v['draws']),len(v['consumed']),len(v['reads']),
              round(sum(p[1] for p in v['reads'])/1024))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('capture',type=Path)
    p.add_argument('first',type=int)
    p.add_argument('last',type=int)
    p.add_argument('--steps',type=int,default=24)
    p.add_argument('--src',type=Path)
    p.add_argument('--save',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    src=a.src or checked_06c()
    with tempfile.TemporaryDirectory(dir=LAB) as tmp:
        path=Path(tmp)
        exe=compiler(src,path/'desktop',instrument)
        obj=run(exe,a.capture,a.first,a.last,a.steps,path,a.save)
        display(obj)
        if a.out:
            with a.out.open('x') as f:json.dump(obj,f)

if __name__=='__main__':main()
