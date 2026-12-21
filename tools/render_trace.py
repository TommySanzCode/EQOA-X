"""Render the supplied CHAR mesh through original VU words and a host GS subset."""
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.character_playback import open_archive, objects, CHAR
from tools.asset_formats import surface_mips
from tools.pose_matrices import MatrixEE
from tools.vu_skin import input_packets
from tools.vu_draw import DrawVU, QW, real, require, f32
from tools.ee_render import Pass, Scene, globals_qwords, material_qwords, pair, clip_matrix
from tools import ee_render_oracle as ee_cpu
from tools.gif_path import Display, build, decode, globals_from, project, png

OUT=ROOT/'analysis/render'
SIZE=512
# Deliberate test camera, GS origin and viewport in place of a captured scene.
VIEW=clip_matrix(0,0,SIZE,SIZE,SIZE,SIZE,4096,12288)
ORIGIN=(16*(2048-256),)*2


def camera(angle=0.35):
    c,s=math.cos(angle),math.sin(angle)
    return ((1.25*c,0,0.75*s,0.18*s),(0,1.25,0,0),
            (1.25*s,0,-0.75*c,-0.18*c),(0,-1.0625,0,1))


def checked_globals(scene):
    cpu=ee_cpu.RenderEE()
    cpu.reset()
    cpu.scene(scene)
    cpu.run(ee_cpu.CALC)
    cpu.run(ee_cpu.UPLOAD,ee_cpu.DEVICE,ee_cpu.CURSOR)
    start=ee_cpu.PACKETS+32
    words=dict(enumerate(QW.iter_unpack(cpu.mem[start:start+21*16])))
    require(words==globals_qwords(scene),'linked EE globals mismatch')
    return words


def resources():
    doc=json.loads((ROOT/'reverse_engineering/asset_research/character_mesh_examples/char_sprite_0006aeb9.json').read_bytes())
    palette=next(e for e in doc['material_palettes'] if e['dictionary_id']==0x4b9c21a4)
    materials=palette['materials']
    ids=sorted({l['surface_id'] for m in materials for l in m['layers']})
    require(len(ids)==4 and len(materials)==8 and all(len({l['surface_id'] for l in m['layers']})==1
            for m in materials),'unexpected palette')
    textures={}
    with open_archive(ROOT/'extracted',CHAR) as (buf,_):
        for obj in objects(buf):
            if obj.offset>=0x85a45: break
            if obj.offset<0x6aeb9 or obj.kind!=0x1000: continue
            key,fmt,_,w,h,stride,pos=next(surface_mips(buf,obj))
            if key not in ids: continue
            require(fmt==1 and w==stride==h and w in (64,128),'expected square indexed texture')
            # Logical palette expansion. The alpha normalization is a host
            # convention for this diagnostic, not a captured VRAM transfer.
            start=obj.payload+24
            colors=[bytes((r,g,b,(a+1)//2)) for r,g,b,a in struct.iter_unpack('<4B',buf[start:start+1024])]
            pixels=b''.join(colors[x] for x in buf[pos:pos+h*stride])
            textures[key]=(0x1000+ids.index(key)*0x100,w,h,pixels)
    require(sorted(textures)==ids,'missing skin surfaces')
    return materials,textures


def upload(material,textures,ms,cpu=None):
    passes=[]
    for layer in material['layers']:
        require(layer['wrap_mode']==0 and not layer['flags'],'material mode')
        uv=layer['uv_matrix']
        phase=tuple(f32(rate*ms*0.001) for rate in layer['uv_rate'])
        require(all(abs(v)<=1 for v in phase),'timeline beyond initial phase')
        passes.append(Pass('textured',layer['blend_mode'],layer['color'],0,
                           (uv[:3],uv[3:6],uv[6:9]),phase))
    # Runtime field +0xc is initialized at 00818500. The zero ESF field
    # does not suppress depth tests on these version-3 materials.
    require(material['flags']==0,'unverified material flags')
    q=material_qwords(passes,0x13)
    if cpu is not None:
        cpu.reset()
        cpu.material(passes,0x13)
        cpu.put(ee_cpu.DEVICE+0x4598,1)
        cpu.run(ee_cpu.ADD,ee_cpu.DEVICE,ee_cpu.MAT,ee_cpu.CURSOR)
        start=ee_cpu.REF+16
        observed=dict(enumerate(QW.iter_unpack(cpu.mem[start:start+len(q)*16]),435))
        require(q==observed,'linked material mismatch')
        q=observed
    for j,layer in enumerate(material['layers']):
        base,w,h,_=textures[layer['surface_id']]
        # Cache-resident, level-zero RGBA32 diagnostic texture. Preserve the
        # mode bits supplied by the reconstructed EE pass builder.
        idx=436+17*j+5
        old=q[idx][0]|q[idx][1]<<32
        tex=(old&~((1<<34)-1))|base|(w//64<<14)|((w.bit_length()-1)<<26)|((h.bit_length()-1)<<30)
        q[idx]=pair(tex,6)
    return q


def reference_frames():
    return json.loads(subprocess.check_output(['node','tools/skin_reference.js'],cwd=ROOT))


def check_strip(lib,g,m,n,expected,ref,start):
    # Compare the 013d stage with the independent C formula on identical
    # compacted inputs. Use viewer geometry as the separate skinning check.
    errors=[0.]*4
    for j in range(n):
        base=m.top+1+j*4
        rows=[list(map(real,row)) for row in m.mem[base:base+4]]
        for k,name in ((0,'positions'),(2,'normals')):
            errors[0]=max(errors[0],*(abs(a-b) for a,b in zip(rows[k][:3],ref[name][start+j])))
        code,out=project(lib,g,rows)
        screen,uv,color=m.mem[142+j*3:145+j*3]
        for k in range(4):
            mask=0x7fff if k==3 else 0xffffffff
            errors[1]=max(errors[1],abs((screen[k]&mask)-(int(out[3][k]*16)&mask)))
            errors[2]=max(errors[2],abs(real(uv[k])-out[1][k]))
            errors[3]=max(errors[3],abs(real(color[k])-out[2][k]))
        if j>=2 and not code:
            expected['interior_endpoints']+=1
    require(errors[0]<2e-6 and errors[1]<=1 and errors[2]<1e-5 and errors[3]<3e-6,
            f'projection disagreement {errors}')
    return errors


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    lib=build(ROOT/'analysis/bin')
    materials,textures=resources()
    packing,packets=input_packets()
    refs=reference_frames()
    m=DrawVU()
    ee=MatrixEE()
    material_ee=ee_cpu.RenderEE()
    frames=[]
    log=[]
    binary=bytearray()
    total=Counter()
    contact=bytearray(3*SIZE*3*SIZE*4)
    for frame_no,ref in enumerate(refs):
        ms=ref['ms']
        matrices,_,_=ee.upload(ref)
        scene=Scene(viewport=VIEW,projection=camera(),packing=(*[2.**(-k) for k in packing],1/127))
        state=checked_globals(scene)
        palette=[upload(mat,textures,ms,material_ee) for mat in materials]
        g=globals_from(state)
        display=Display(lib,SIZE,SIZE,offset=ORIGIN)
        for surface in textures.values(): display.bind(*surface)
        i=0
        worst=[0.]*4
        before=m.steps
        for strip,(material,unpacked) in enumerate(packets):
            q=palette[material]
            m.setup({**state,**q},314 if strip%2 else 21)
            kicks=m.weighted(unpacked,matrices)
            n=unpacked[0][0]
            errors=check_strip(lib,g,m,n,total,ref,i)
            worst=list(map(max,worst,errors))
            i+=n
            for pc,addr,data in kicks:
                prim,values=decode(data)
                total['ad_packets' if prim is None else 'draw_packets']+=1
                if prim is not None:
                    total['fan_packets' if prim&7==5 else 'strip_packets']+=1
                    total['adc_vertices']+=sum(v[1] for v in values)
                display.consume(data)
                log.append((ms,strip,material,hex(pc),addr,len(binary),len(data),
                            'ad' if prim is None else hex(prim),len(values)))
                binary.extend(data)
        image=display.image()
        name=f'frame_{ms:04d}.png'
        (OUT/name).write_bytes(image)
        for y in range(SIZE):
            j=4*((frame_no//3*SIZE+y)*3*SIZE+(frame_no%3)*SIZE)
            contact[j:j+4*SIZE]=bytes(display.pixels[4*y*SIZE:4*(y+1)*SIZE])
        frames.append(dict(ms=ms,file=name,sha256=sha(image),steps=m.steps-before,
                           input_vertices=i,triangles=display.triangles,fragments=display.fragments,
                           max_delta=dict(zip(('geometry','fixed_units','uvq_fog','color'),worst))))
        require(i==332 and display.fragments>0,'empty or incomplete frame')
    contact[3::4]=bytes([255])*(len(contact)//4)
    (OUT/'contact.png').write_bytes(png(SIZE*3,SIZE*3,bytes(contact)))
    with (OUT/'packets.tsv').open('w',encoding='utf8',newline='') as stream:
        w=csv.writer(stream,delimiter='\t',lineterminator='\n')
        w.writerow('ms strip material pc address offset bytes prim elements'.split())
        w.writerows(log)
    (OUT/'path1.bin').write_bytes(binary)
    report=dict(scope='Disc skin and material inputs. Supplied projection, lighting, cache addresses and '
                       'clock. VU words interpreted under host arithmetic. Host diagnostic framebuffer.',
                frames=frames,counts=total,steps=m.steps,distinct_pairs=len(m.trace),kicks=len(log),
                packet_bytes=len(binary),sha256=sha(binary),
                textures={hex(k):[hex(b),w,h,sha(data)] for k,(b,w,h,data) in textures.items()},
                indirect={f'{a:03x}->{b:03x}':n for (a,b),n in sorted(m.calls.items())})
    (OUT/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print('Render',len(frames),'frames',m.steps,'steps',len(log),'kicks',total)


if __name__=='__main__':
    run()
