"""Room 206 transient statics and collision in one guest address space."""
import json
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools import contact, contact_scene, scene_compare
from tools.static_actor import (StaticEE, PlacementModel, catalogue, compare_record, ROOM_IN,
                                ROOM_OUT, SCENE, STREAM, ZONES, PARSER, DICT, FLUSH)
from tools.scene_oracle import actor
from tools.scene_disc import load_world
from tools.room_trace import LAVA, object_at, resources, ROOM_FILE
from tools.contact_actor import StaticScene, Placed, FILTER_VT, FLOOR_VT
from tools.contact_scene import trace_rooms, FILTER, TRANSLATIONS, IDENTITY
from tools.collision_geometry import room206, parse, ROOM_COLLISION
from tools.ee_render_oracle import boot, BOOT
from tools.ee_render import matrix, inverse_affine, normalized, fl
from tools.map_systems import Evidence, OUT, check
from tools.pose_oracle import BASE, bits, real

COLLIDE, PROBE, START, END = 0x6000,0x6800,0x6900,0x6910
SLOTS, POOL, LIGHTS = 0x9000,0x8000,0x7000
ROOM = 206
RANGES = contact.RANGES+contact_scene.RANGES+(
    (0x8006a8,0x800738),(0x84e0d0,0x84e570),(0x8547c8,0x854ae0),
    (0x854ff8,0x8552e8),(0x8b5b50,0x8b5c60),(0x8b6020,0x8b6100),
    (0x8b2258,0x8b2718),(0x851bc0,0x851ee8),(0x859880,0x859b20),
    (0x856f70,0x8572a8),(0x857778,0x857a08),(0x857ff0,0x8582b0),
    (0x8506d8,0x850db8),(0x8a4af8,0x8a5550),(0x8a57d0,0x8a58f8),
    (0x8aa490,0x8aa678),(0x8aa130,0x8aa140),(0x80a7a0,0x80aa40),
    (0x855690,0x8558b0),(0x8595d0,0x8597a8),(0x880168,0x880328),(0x882548,0x8825b8),
    (0x889990,0x8899a0),(0x88b1c8,0x88b3c0),(0x89b0c0,0x89b230),
    (0x827658,0x827668),(0x826ae0,0x826b60),
    (0x85f8d0,0x85fd70),(0x86eea8,0x86ef94),(0x8718e0,0x8718f0),
    (0x89b570,0x89b580),(0x80c520,0x80c598),(0x80ddf8,0x80df74),
    (0x88cb98,0x88cba8),(0x8a3f00,0x8a3f28),(0x882ae0,0x882b00),
    (0x88e060,0x88e0e0),(0x88e3c0,0x88e4a0),(0x85f550,0x85f700),
    (0x860350,0x860690),(0x871138,0x8711e8),(0x8718d8,0x8718e0),
    (0x871ba8,0x871de8),(0x857a08,0x857c00),(0x8572a8,0x8573c8),
    (0x805b18,0x805d18),(0x80cb10,0x80cd10),(0x872c10,0x872e50),
    (0x872f28,0x872fe0),(0x873320,0x873400),(0x875cf0,0x876600))
KINDS={0x2000:(1,4),0x2310:(1,4),0x2a00:(7,15),0xc100:(10,19),0x2c00:(11,20),
       0xc300:(14,26)}


class LiveRoom(StaticEE):
    """Keep actor pointers, stamps and all three list orders in their original locations."""
    def __init__(self,e,w,data):
        super().__init__(e,w,data)
        self.route=[]
        self.meshes={}
        self.primitives={}
        self.geometry={}
        self.world=w
        self.words.update({pc:e.read(pc) for lo,hi in RANGES for pc in range(lo,hi,4)})
        elf=boot()
        for pc,size in ((0x1197b0,44),(0x119a70,36)):
            self.words.update({a:struct.unpack_from('<I',elf,a-BOOT)[0] for a in range(pc,pc+size,4)})
        self.image=bytearray(self.image)
        self.run(0x80c4f0,IDENTITY)
        for target,slots in ((SCENE+0x3e4,SLOTS),(COLLIDE+0x210,POOL),(SCENE+0x42c,LIGHTS)):
            struct.pack_into('<6i',self.mem,target,0,64,slots,0,-1,-1)
            for i in range(64):
                self.store(slots+12*i+4,i+1 if i<63 else -1)
        for p in self.rooms.values():
            self.store(p+0x1c,-1)
        self.store(SCENE+0x4ba8,COLLIDE)
        self.store(PARSER+0x14,COLLIDE)
        shifts=room206().translations
        self.store(ZONES+0x54,len(shifts))
        self.store(ZONES+0x58,TRANSLATIONS)
        for j,v in enumerate(shifts):
            struct.pack_into('<3f',self.mem,TRANSLATIONS+12*j,*v)

    def store(self,addr,value,n=4):
        if IDENTITY<=addr<=IDENTITY+64-n:
            self.image[addr-BASE:addr-BASE+n]=value.to_bytes(n,'little')
        else:
            if addr in getattr(self,'tracking',{}):
                self.route.append(self.tracking[addr])
            super().store(addr,value,n)

    def service(self,pc,r,f):
        a,b,n=r[4:7]
        if pc==0x1309bc:
            check((a,b,n)==(COLLIDE+0x90,TRANSLATIONS,72),'zone translations')
            self.mem[a:a+n]=self.mem[b:b+n]
            r[2]=a
        elif pc==0x127328:
            f[0]=bits(real(f[12])**real(f[13]))
        elif pc==0x8e0938 and a in (0x10,0x4c,0x5c,0xe4,0x440):
            r[2]=self.heap
            self.allocs.add(self.heap)
            self.heap+=(a+15)&~15
            check(self.heap<0x1f0000,'allocation overlap')
        elif pc==0x130b70:
            check(b==0 and 0xc0000<=a<=a+n<=self.heap,'particle attributes fill')
            self.mem[a:a+n]=bytes(n)
            r[2]=a
        elif pc==0x8076c8 and self.file_stack[-1][0] in (0x1220,0x1110,0x1200,0xc000):
            self.pos=self.file_stack.pop()[3]
            r[2]=0
        else:
            super().service(pc,r,f)

    def sprite(self,i):
        check(0<=i<64,'sprite slot')
        return self.read(SLOTS+12*i)

    def resource(self,off,key):
        """Parse directly into the scene. The dispatch result need not be the new slot."""
        self.pos=off
        self.store(PARSER,0)
        result=self.run(0x8547c8,PARSER,step_limit=3000000)
        check(result>=0 and not self.file_stack and self.pos==object_at(self.data,off)[3],
              'resource parse')
        check(self.run(0x800618,DICT,key,0x6a00,0x6a04)==1,'resource dictionary')
        slot=self.read(0x6a04)
        kind=object_at(self.data,off)[0]
        check(self.read(0x6a00)==(24 if kind==0x2e00 else KINDS[kind][1]),'resource type')
        check(self.read(self.sprite(slot))==key,'dictionary key')
        check(self.run(0x87fbf0,SCENE,slot)==0,'fixture ownership')
        self.validate_resource(slot,off)
        return slot

    def validate_resource(self,slot,off,translations=None):
        """Compare live buffer bytes and decoded membership to independent disc reads."""
        kind,_,_,end=object_at(self.data,off)
        ptr=self.sprite(slot)
        self.primitives[slot]=[]
        if kind==0x2e00:
            check(self.read(ptr+0x34)==12,'stream audio type')
            self.meshes[slot]=()
            return
        check(self.read(ptr+0x34)==KINDS[kind][0],'sprite type')
        if kind!=0xc100:
            box=off+(32 if kind==0x2310 else 28)
            check(self.mem[ptr+8:ptr+32]==self.data[box:box+24],'sprite box')
        p=object_at(self.data,off+12)[3]
        mesh=()
        if kind in (0x2000,0x2310):
            while object_at(self.data,p)[0]!=0x4200:
                if object_at(self.data,p)[0]==0x1200:
                    key,_,_,_,vertices=struct.unpack_from('<5I',self.data,p+12)
                    self.primitives[slot].append((f'{key:08x}',vertices))
                p=object_at(self.data,p)[3]
                check(p<end,'collision child missing')
            check(object_at(self.data,p)[3]==end,'collision child extent')
            if translations is None:
                translations=room206().translations if kind==0x2310 else ()
            geo=room206() if p==ROOM_COLLISION else parse(self.data,p,translations)
            i=self.read(ptr+0x44)
            buff=self.read(POOL+12*i)
            storage=self.read(buff+0x58)
            header=bytearray(geo.header(storage))
            struct.pack_into('<I',header,4,1)
            check(self.mem[buff:buff+0x5c]==header and
                  self.mem[storage:storage+len(geo.arrays)]==geo.arrays,'collision buffer bytes')
            self.geometry[ptr]=geo
            mesh=(contact.Face*len(geo.triangles))(*(contact.Face(*t[:4]) for t in geo.triangles))
        elif kind in (0x2a00,0x2c00):
            tag,_,n,table=object_at(self.data,p)
            check(tag==kind+0x20 and 0<n<=5,'child container')
            p+=12
            offsets={}
            for _ in range(n):
                offsets[struct.unpack_from('<I',self.data,p+24)[0]]=p
                p=object_at(self.data,p)[3]
            check(p==table,'child extent')
            group=kind==0x2c00
            for i in range(n):
                pos=table+16+i*(32 if group else 8)
                key,=struct.unpack_from('<I',self.data,pos)
                dest=ptr+(0x44+32*i if group else 0x4c+8*i)
                child=self.read(dest)
                check(self.read(self.sprite(child))==key,'child dictionary')
                self.validate_resource(child,offsets[key])
                self.primitives[slot].extend(self.primitives[child])
                if group:
                    check(self.mem[dest+4:dest+32]==self.data[pos+4:pos+32],'group transform')
                else:
                    check(self.mem[dest-4:dest]==self.data[pos+4:pos+8],'LOD distance')
            if group:
                check(n==2 and struct.unpack_from('<7f',self.mem,ptr+0x48)==(0,0,0,1,0,0,0),
                      'room 206 group')
                mesh=self.meshes[self.read(ptr+0x44)]
                check(not self.meshes[self.read(ptr+0x64)],'second child is particle')
            else:
                # 0086eea8 dispatches the first child at +4c. The 204 LOD
                # has geometry, unlike the previous room 206 fixture.
                mesh=self.meshes[self.read(ptr+0x4c)]
        self.meshes[slot]=mesh

    def init(self,start,end,radius):
        struct.pack_into('<3f',self.mem,START,*start)
        struct.pack_into('<3f',self.mem,END,*end)
        self.run(0x83ce88 if radius else 0x83c7a8,PROBE,START,END,f12=radius)

    def scene(self,radius,floor=False):
        self.route.clear()
        self.store(FILTER+16,FLOOR_VT if floor else FILTER_VT)
        self.mem[FILTER+4:FILTER+16]=b'\x55'*12
        seq=self.read(SCENE+0x48),self.read(SCENE+0x544)
        hit=self.run(0x8814f8 if radius else 0x8815a8,SCENE,PROBE,FILTER,step_limit=4000000)
        check((self.read(SCENE+0x48),self.read(SCENE+0x544))==(seq[0]+1,seq[1]+1),'query stamps')
        return hit



class SharedProbe(contact.Comparison):
    """Use the existing host mesh without reinitializing the live guest heap."""
    def __init__(self,lib,ee,room_slot):
        self.ee=ee
        self.lib=lib
        self.mesh=ee.meshes[room_slot]

    def verify(self,p,label):
        n=0x60 if p.radius else 0x58
        actual=self.ee.mem[PROBE:PROBE+n]
        if actual!=bytes(p)[:n]:
            diff=[(i,actual[i:i+4].hex(),bytes(p)[i:i+4].hex()) for i in range(0,n,4)
                  if actual[i:i+4]!=bytes(p)[i:i+4]]
            raise ValueError(f'{label} probe differs {diff}')


class RoomComparison:
    object_hit=StaticScene.object_hit

    def __init__(self,lib,sl):
        self.lib,self.sl=lib,sl
        data=LAVA.read_bytes()
        directory,t,_,rr,self.types=catalogue(data)
        self.records=rr[ROOM]
        self.directory=directory
        self.slots={}
        self.actors=[]
        self.occupancy={}
        self.transformed={}
        self.room_loaded=True
        self.ee=m=LiveRoom(Evidence(),load_world(),data)
        self.room=m.rooms[0,ROOM]
        m.parse(0x8558b0,t,ZONES+0x6c)
        m.store(self.room+0x2c,-1)
        m.store(self.room+0x34,-1)
        m.parse(0x854ff8,ROOM_FILE,self.room)
        key=resources(data)[0]
        check(m.run(0x8b2258,ZONES,ROOM,STREAM)==0 and
              m.requests==[(key,*directory[key])],'room mesh request')
        self.room_slot=m.resource(directory[key][0],key)
        check(m.run(0x8b2258,ZONES,ROOM,STREAM)==0 and
              m.read(self.room+0x1c)==self.room_slot and m.released==[1],'room mesh binding')
        self.m=SharedProbe(lib,m,self.room_slot)
        self.phase=[]
        self.model=PlacementModel(sl,m.world,self.records,64)

    def snapshot(self,name):
        m=self.ee
        self.phase.append(dict(stage=name,flags=m.read(self.room),queue=m.read(SCENE+0x44c),
                               lights=m.read(SCENE+0x42c),sprites=m.read(SCENE+0x3e4),
                               buffers=m.read(COLLIDE+0x210),actors=len(m.handles()),
                               links=len(m.records()),tickets=len(m.requests)-len(m.released)))

    def pump(self,expected):
        m=self.ee
        check(m.run(ROOM_IN,ZONES,ROOM,STREAM)==0 and m.read(self.room)==(expected|1),'room poll')

    def proxies(self):
        m=self.ee
        self.pump(0)
        start=self.records[0].offset-40
        check(m.requests[1:]==[(None,start,40+48*len(self.records))],'actor read request')
        m.parse(0x8552e8,start)
        self.model.compare(m)
        for i,rec in enumerate(self.records):
            compare_record(m,i,rec)
        m.ready.add(2)
        self.pump(8)
        check(m.requests[2:]==[(r.key,*self.directory[r.key]) for r in self.records],'zone reads')
        self.snapshot('proxies')

    def resources(self):
        m=self.ee
        for key in dict.fromkeys(r.key for r in self.records):
            self.slots[key]=m.resource(self.directory[key][0],key)
        self.pump(0x18)
        check(all(m.read(actor(i)+0x40)==12 for i in range(14)),'waiting for lighting')
        self.model.compare(m)
        self.snapshot('sprites')

    def finish(self):
        m=self.ee
        ticket=len(m.requests)
        key,start,length=m.requests[-1]
        check(key is None and object_at(m.data,start)==(0x3290,0,2,start+length),'lighting ticket')
        m.store(PARSER,0)
        m.parse(0x855690,start)
        m.store(PARSER,1)
        m.ready.add(ticket)
        self.pump(0x38)
        self.snapshot('queued')
        check(m.released==list(range(1,ticket+1)) and m.read(SCENE+0x44c)==14,'ready')
        self.model.compare(m)
        check(m.run(FLUSH,SCENE)==0,'deferred placement')
        self.lights={}
        self.copies={}
        for i,r in enumerate(self.records):
            source=self.slots[r.key]
            off=self.directory[r.key][0]+(16 if self.types[r.key]==0x2e00 else 28)
            check(self.model.replace(i,struct.unpack_from('<6f',m.data,off))==0,'host placement')
            local=matrix(self.model.state.actors[i].matrix)
            ptr=actor(i)
            slot=m.read(ptr+0x60)
            check(m.read(ptr+0x40)==8,'actor enabled')
            if slot!=source:
                check(m.read(m.sprite(slot)+0x38)==source,'copy source')
                self.copies[i]=slot
            light=m.read(ptr+0x6c)
            if light!=0xffffffff:
                self.lights[i]=light
            self.actors.append(Placed(i,r.key,r.placement,m.meshes[source],local,
                                      inverse_affine(local),slot,ptr))
        for zone,room,i in self.model.compare(m,range(14)):
            self.occupancy.setdefault((zone,room),[]).append(i)
        check(len(self.copies)==7 and sorted(self.lights.values())==list(range(10)),'bindings')
        pos=start+40
        self.colors={}
        for j in range(10):
            tag,_,count,limit=object_at(m.data,pos)
            ordinal,n=struct.unpack_from('<2I',m.data,pos+24)
            check(tag==0x6010 and count==n+1 and self.lights[ordinal]==j and
                  m.read(m.read(self.room+0x48)+4*j)==j,'light ordinal')
            pos+=32
            self.colors[ordinal]=[]
            for _ in range(n):
                color_tag,_,_,end=object_at(m.data,pos)
                key,colors=struct.unpack_from('<2I',m.data,pos+12)
                check(color_tag==0x1220 and pos+20+colors*4==end,'color payload')
                self.colors[ordinal].append((f'{key:08x}',colors))
                pos=end
            check(pos==limit,'lighting extent')
            parent=self.slots[self.records[ordinal].key]
            check(self.colors[ordinal]==m.primitives[parent],'color keys and primitive vertex counts')
        check(pos==start+length,'lighting object')
        self.snapshot('resident')

    def teardown(self):
        m=self.ee
        check(m.run(ROOM_OUT,ZONES,ROOM,STREAM)==0 and not m.handles() and not m.records(),
              'actor release')
        check(not m.read(SCENE+0x42c) and m.read(self.room)==1 and not m.read(self.room+0x3c,16),
              'lighting and room cleanup')
        self.actors.clear()
        self.occupancy.clear()
        for slot in self.slots.values():
            check(m.read(m.sprite(slot)+4)==1 and m.run(0x87fc18,SCENE,slot)==0,'source release')
        self.snapshot('statics removed')

    def release_room(self):
        m=self.ee
        check(m.run(0x8b2698,ZONES,ROOM,STREAM)==0 and
              m.read(self.room+0x1c)==0xffffffff,'room out')
        self.room_loaded=False
        check(m.run(0x87fc18,SCENE,self.room_slot)==0,'room resource release')
        check(m.allocs=={m.read(ZONES+0x70)} and not m.read(DICT) and
              not m.read(COLLIDE+0x210) and not m.read(SCENE+0x3e4),'pool leak')
        self.snapshot('room mesh removed')

    def predict(self,start,end,radius):
        ee=self.ee
        start,end,radius=tuple(map(fl,start)),tuple(map(fl,end)),fl(radius)
        winner=None
        seen=set()

        def intersect(z,r,best):
            nonlocal winner
            hit=None
            if self.room_loaded and (z,r)==(0,ROOM):
                surface=self.m.sweep(start,end,radius,False)
                if surface and (not best or surface.fraction<best.fraction):
                    hit=surface._replace(normal=normalized(tuple(v+0. for v in surface.normal)))
                    winner=None
            for i in self.occupancy.get((z,r),()):
                if i in seen:
                    continue
                seen.add(i)
                for obj in self.transformed.get(i,(self.actors[i],)):
                    candidate=self.object_hit(obj,start,end,radius,hit or best)
                    if candidate:
                        winner,hit=obj,candidate
                        break
            return hit

        route,best=trace_rooms(ee.world,start,end,radius,intersect)
        return route,best,winner

    def cast(self,start,end,radius):
        ee=self.ee
        route,best,winner=self.predict(start,end,radius)
        p=self.m.init(start,end,radius)
        check(ee.scene(radius)==int(best is not None) and ee.route==route,'room traversal')
        if best:
            p.fraction,p.normal[:],p.kind=best.fraction,best.normal,best.kind
            expected=struct.pack('<iii',winner.pointer if winner else -1,
                                 winner.slot if winner else self.room_slot,-1)
        else:
            expected=b'\x55'*12
        check(ee.mem[FILTER+4:FILTER+16]==expected,'hit ownership')
        self.m.verify(p,'same scene')
        return dict(winner=winner.ordinal if winner else None,hit=best._asdict() if best else None)

    def vertical(self,i,radius):
        x,y,z=self.records[i].placement[:3]
        return self.cast((x,y+6,z),(x,y-2,z),radius)



def child_pose(q,local):
    """Independently build the local transform, then compose it with the actor."""
    from dataclasses import replace
    from tools.ee_render import multiply
    s=scene_compare.state(q.sl,q.ee.world,count=1)
    a=s.actors[0]
    a.hpr[:]=local[:3]
    a.scale=local[3]
    a.location[:]=local[4:]
    bounds=(scene_compare.F*6)(-1,-1,-1,1,1,1)
    check(q.sl.eqoa_scene_update(s,0,bounds)==0,'child matrix')
    parent=q.actors[0]
    world=multiply(matrix(a.matrix),parent.world)
    return replace(parent,world=world,inverse=inverse_affine(world))


def competition(q):
    """Controlled override only in the private instance, restored before unloading."""
    m=q.ee
    parent=q.actors[0]
    group=m.sprite(parent.slot)
    base=group+0x44
    saved=m.mem[base:base+64]
    child=m.read(base)
    transforms={'lower':(.18,0,0,.875,0,.15,0),'upper':(-.3,0,0,1.125,0,.85,0),
                'offset':(.33,0,0,1,4,.25,0)}
    projected={key:child_pose(q,v) for key,v in transforms.items()}
    trials=[]
    try:
        for radius in (0.,.6):
            results=[]
            for order in (('lower',),('upper',),('lower','upper'),('upper','lower'),('offset','upper')):
                m.store(group+0x40,len(order))
                for j,name in enumerate(order):
                    struct.pack_into('<I7f',m.mem,base+32*j,child,*transforms[name])
                q.transformed[0]=tuple(projected[name] for name in order)
                result=q.vertical(0,radius)
                check(result['winner']==0,'competing child contact')
                results.append(result['hit'])
            low,high,*combined=results
            check(low['fraction']>high['fraction'] and combined==[low,high,high],'child order')
            trials.append(dict(radius=radius,lower=low,upper=high,
                               expected_order=['lower','upper','lower+upper','upper+lower','offset+upper'],
                               fractions=[r['fraction'] for r in results]))
    finally:
        m.store(group+0x40,2)
        m.mem[base:base+64]=saved
        q.transformed.clear()
    return dict(transforms=transforms,trials=trials)



def audit():
    reference=json.loads((OUT/'contact_room.json').read_bytes())['casts']
    with contact.library() as lib, scene_compare.library() as sl:
        q=RoomComparison(lib,sl)
        m=q.ee
        q.snapshot('room only')
        # Replay representative casts throughout the transition. The same pointers,
        # lists and scene stamps remain live for the entire experiment.
        def probe():
            return [q.vertical(i,r) for i,r in ((0,0.),(3,.6),(5,0.),(8,.6))]
        baseline=probe()
        q.proxies()
        check(probe()==baseline,'pending proxy changed contact')
        q.resources()
        check(probe()==baseline,'premature static collision')
        q.finish()
        resident=probe()
        casts=[]
        for i,rec in enumerate(q.records):
            for radius in (0.,.6):
                x,y,z=rec.placement[:3]
                casts.append(dict(ordinal=i,key=f'{rec.key:08x}',start=[x,y+6,z],end=[x,y-2,z],
                                  radius=radius,**q.vertical(i,radius)))
        check(json.loads(json.dumps(casts))==reference,'changed room 206 baseline')
        competing=competition(q)
        check(probe()==resident,'private group restoration')
        links=m.records()
        buffers=[dict(fmt=g.fmt,triangles=len(g.triangles),bytes=len(g.arrays))
                 for g in m.geometry.values()]
        q.teardown()
        check(probe()==baseline,'static unload changed room')
        q.release_room()
        check(all(not test['hit'] for test in probe()),'removed mesh still collides')
        required=(0x854ff8,0x8b2258,0x8547c8,0x859880,0x851bc0,0x8506d8,0x857778,0x857ff0,
                  0x856f70,0x8583a8,0x860350,0x871ba8,0x89b920,0x855690,0x8595d0,0x882548,
                  ROOM_IN,FLUSH,0x85f8d0,0x85fb20,0x8814f8,0x8815a8,ROOM_OUT,0x8b2698,0x8a5890)
        check(set(required)<=m.visited,'missing linked dispatch')
        return dict(scope='LAVASTM zone 0 room 206. One guest scene. Null raster, controlled file and ticket services.',
                    stages=q.phase,tickets=m.requests,returned=m.released,lighting=q.lights,
                    copies=q.copies,links=links,buffers=buffers,baseline_casts=len(casts),
                    skipped_color_keys_counts=q.colors,
                    actor_wins=sum(x['winner'] is not None for x in casts),
                    transition=dict(ordinal_radius=[[0,0],[3,.6],[5,0],[8,.6]],
                                    mesh_only=baseline,resident=resident),
                    controlled_child_substitution=competing,
                    required_entries=[f'{a:08x}' for a in required],
                    steps=m.steps,unique_words=len(m.visited))


def verify(write=False):
    report=audit()
    path=OUT/'static_contact.json'
    payload=(json.dumps(report,indent=2)+'\n').encode()
    if write and not path.exists():
        with path.open('xb') as f:
            f.write(payload)
    check(path.read_bytes()==payload,'static contact evidence changed')
    return report


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='create missing evidence only')
    result=verify(parser.parse_args().write)
    print(result['steps'],'instructions,',result['baseline_casts'],'reference casts')
