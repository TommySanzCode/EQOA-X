"""Connect linked room translations, supplied VIF strips, VU1 and a GS projection."""
from collections import Counter
import json
import math
from pathlib import Path
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools import room_trace
from tools.ee_render import Scene, clip_matrix
from tools.gif_path import build, Display, decode
from tools.pose_oracle import PoseEE, Word, BASE
from tools.render_trace import checked_globals, upload, sha, OUT
from tools.vu_draw import DrawVU, QW, real, require

ZONE,VIEW,RASTER,PACKET=0x400,0x1000,0x2000,0x8000
SIZE=768
ORIGIN=(5434.,48.,5295.)
TRANSLATIONS=8330632


class TranslationEE(PoseEE):
    def __init__(self):
        super().__init__()
        targets=((0x8b02d8,0x8b038c),(0x81ca28,0x81ca80),(0x824a68,0x824b00))
        self.words={pc:Word.unpack_from(self.image,pc-BASE)[0] for a,b in targets for pc in range(a,b,4)}

    def service(self,pc,r,f):
        dst,src,n=r[4:7]
        require(pc==0x1309bc and (dst,src,n)==(RASTER+0x49f8,ZONE+0xd0,72),'translation copy')
        self.mem[dst:dst+n]=self.mem[src:src+n]
        r[2]=dst

    def pretranslate(self,data,origin):
        require(room_trace.object_at(data,TRANSLATIONS)==(0x3250,0,0,8330720),'zone offsets')
        n,=struct.unpack_from('<I',data,TRANSLATIONS+12)
        require(n==6,'translation count')
        self.store(ZONE+0x54,n)
        self.store(ZONE+0x58,0x1800)
        raw=data[TRANSLATIONS+16:TRANSLATIONS+16+n*12]
        self.mem[0x1800:0x1800+n*12]=raw
        struct.pack_into('<3f',self.mem,VIEW+0x1c,*origin)
        self.store(RASTER+0x4c24,PACKET)
        require(self.run(0x8b02d8,ZONE,RASTER,VIEW)==0 and self.read(RASTER+0x45e8)==1,'zone adjustment')
        require(self.run(0x824a68,RASTER,RASTER+0x4c24)==0 and self.read(RASTER+0x45e8)==0,'upload')
        end=self.read(RASTER+0x4c24)
        expected=struct.pack('<8I',0x10000021,0,0,0,0,0,0x10000000,0x6c2003a4)
        for xyz in struct.iter_unpack('<3f',raw):
            expected+=struct.pack('<4f',*(a-b for a,b in zip(xyz,origin)),0.)
        expected+=bytes((32-n)*16)
        require(self.mem[PACKET:end]==expected,'unexpected translation packet')
        return dict(enumerate(QW.iter_unpack(expected[32:]),932))


def palette(data):
    _,_,n,end=room_trace.object_at(data,108)
    pos=120
    textures={}
    for j in range(n):
        kind,ver,_,stop=room_trace.object_at(data,pos)
        key,w,h,fmt,levels,count=struct.unpack_from('<6I',data,pos+12)
        require((kind,ver,fmt,count)==(0x1000,0,1,256),'surface format')
        start=pos+36
        colors=[bytes((r,g,b,(a+1)//2)) for r,g,b,a in struct.iter_unpack('<4B',data[start:start+1024])]
        stride,=struct.unpack_from('<I',data,start+1024)
        require(w==h==stride and w<=256 and start+1028+w*h<=stop,'texture extent')
        pixels=b''.join(colors[x] for x in data[start+1028:start+1028+w*h])
        textures[key]=(0x2000+0x200*j,w,h,pixels)
        pos=stop
    require(pos==end==321245,'surface list')
    _,_,n,end=room_trace.object_at(data,pos)
    pos+=12
    records=[]
    for j in range(n):
        kind,version,_,stop=room_trace.object_at(data,pos)
        count,flags,tint=struct.unpack_from('<3I',data,pos+12)
        require((kind,version)==(0x1100,3) and stop==pos+24+count*68,'material layout')
        layers=[]
        for k in range(count):
            fields=struct.unpack_from('<5I12f',data,pos+24+68*k)
            layer_flags,key,wrap,blend,color=fields[:5]
            require(key in textures,'unresolved material surface')
            layers.append(dict(surface_id=key,wrap_mode=wrap,blend_mode=blend,flags=layer_flags,
                               color=list(color.to_bytes(4,'little')),uv_matrix=fields[5:14],
                               uv_rate=fields[15:17]))
        records.append(dict(flags=flags,tint=tint,layers=layers))
        pos=stop
    require(pos==end and len(records)==8,'material list')
    return records,textures


def unpack(blob):
    a,b,c,cmd,n,*pad=struct.unpack_from('<8I',blob)
    require((a,b,c,cmd)==(0,0,0,0x6c018000) and not any(pad) and 3<=n<=30
            and len(blob)==48+32*n,'VIF strip header')
    rows={0:[n,0,0,0]}
    for i in range(n):
        v=struct.unpack_from('<I8hI4b4B',blob,32+i*32)
        require(v[0]==0x6d028001|(i<<2) and v[9]==0x6e028003|(i<<2),'UNPACK V4 addresses')
        require(v[4]==0 and v[7]==1024 and max(v[14:18])<128,'group or packed data')
        for j,k in enumerate((1,5,10,14)):
            rows[i*4+j+1]=[x&0xffffffff for x in v[k:k+4]]
    require(QW.unpack_from(blob,len(blob)-16)==(0,0,0,0x14000225),'MSCAL RStrip3')
    return rows


def camera(angle,elevation,scale):
    c,s=math.cos(angle),math.sin(angle)
    a,b=math.cos(elevation),math.sin(elevation)
    return ((scale*c,scale*s*b,s*a/140,0),
            (0,scale*a,-b/140,0),
            (scale*s,-scale*c*b,-c*a/140,0),(0,0,0,1))


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    lib=build(ROOT/'analysis/bin')
    data=room_trace.LAVA.read_bytes()
    strips=list(room_trace.iter_strips(data))
    materials,textures=palette(data)
    ee=TranslationEE()
    table=ee.pretranslate(data,ORIGIN)
    base=list(map(real,table[932]))[:3]
    xyz=[]
    for k,i,blob in strips:
        rows=unpack(blob)
        for j in range(rows[0][0]):
            p=struct.unpack_from('<3h',blob,36+j*32)
            xyz.append([v/32+b+t for v,b,t in zip(p,base,ORIGIN)])
    limits=[min(a) for a in zip(*xyz)]+[max(a) for a in zip(*xyz)]
    stored=struct.unpack_from('<6f',data,2038045)
    require(len(xyz)==1670 and all(stored[k]<=limits[k]<=limits[k+3]<=stored[k+3] for k in range(3)),
            'decoded geometry outside sprite bounds')
    payloads={}
    for key,blob in room_trace.material_packets().items():
        require(QW.unpack_from(blob)==(0,0,0x10000000,0x6c0001b3|((len(blob)//16-1)<<16)),'pass VIF')
        slots=dict(enumerate(QW.iter_unpack(blob[16:]),435))
        reference=upload(materials[key],textures,0)
        require(set(slots)==set(reference),'material lengths')
        for addr,row in reference.items():
            index=(addr-436)%17
            if index==5:
                tex=slots[addr][0]|(slots[addr][1]<<32)
                key_id=materials[key]['layers'][(addr-436)//17]['surface_id']
                bp,w,h,_=textures[key_id]
                require((tex&0x3fff,1<<(tex>>26&15),1<<(tex>>30&15),tex>>20&63)
                        ==(bp,w,h,19),'indexed TEX0')
            elif index not in (6,7,8):
                require(slots[addr]==row,f'material {key}, address {addr}')
        payloads[key]=slots
    vu=DrawVU()
    viewport=clip_matrix(0,0,SIZE,SIZE,SIZE,SIZE,8192,24576)
    results=[]
    for name,angle,elev,scale in [('overview',.6,.72,.0135),('detail',-.44,.60,.024)]:
        scene=Scene(viewport=viewport,projection=camera(angle,elev,scale),ambient=(.8,.8,.8,0),
                    packing=(1/32,1/1024,1/128,1/127))
        state={**checked_globals(scene),**table}
        display=Display(lib,SIZE,SIZE,offset=(16*(2048-384),)*2)
        for tex in textures.values(): display.bind(*tex)
        counts=Counter()
        before=vu.steps
        binary=bytearray()
        for key,index,packet in strips:
            q=payloads[key]
            vu.setup({**state,**q},21 if index%2==0 else 314)
            for offset,row in unpack(packet).items(): vu.load(vu.top+offset,row)
            for pc,addr,blob in vu.execute(0x225):
                prim,entries=decode(blob)
                counts['ad' if prim is None else 'fan' if prim&7==5 else 'strip']+=1
                display.consume(blob)
                binary.extend(blob)
        require(display.fragments>0,'blank room')
        image=display.image()
        (OUT/f'room_{name}.png').write_bytes(image)
        (OUT/f'room_{name}.bin').write_bytes(binary)
        results.append(dict(view=name,camera=[angle,elev,scale],triangles=display.triangles,
                         pixel_writes=display.fragments,packets=counts,bytes=len(binary),
                         stream_sha256=sha(binary),image_sha256=sha(image),steps=vu.steps-before))
    result=dict(room=206,translation_table_offset=TRANSLATIONS,origin=ORIGIN,
                relative_group_0=base,translation_steps=ee.steps,translation_pcs=len(ee.visited),
                positions=len(xyz),decoded_bounds=limits,bounds_on_disc=stored,
                strips=len(strips),material_indices=sorted({i for i,_,_ in strips}),
                views=results,distinct_pairs=len(vu.trace))
    (OUT/'room.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(result)


if __name__=='__main__':
    run()
