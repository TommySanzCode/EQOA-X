"""Disc-backed static actor reconstruction and comparison to SUPPORT words."""
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))

from tools.map_systems import Evidence
from tools.room_trace import LAVA, DIRECTORY, READ, FILE, RoomEE, object_at, resources
from tools.scene_disc import check, load_world
from tools.scene_lifetime import LifetimeEE
from tools.scene_oracle import ZONES, SCENE, SLOTS, actor

PARSER, STREAM, DICT, NODES, DIR, QUEUE = 0xb0000, 0xb0100, 0xb0200, 0xb0300, 0xb1000, 0xb4000
ROOM_IN, ROOM_OUT = 0x8b2718, 0x8b2bd8
BULK, REPLACE, FLUSH = 0x8881d8, 0x888308, 0x888060
IN, COMPLETE, HALT, OUT = 0x8886f8, 0x888850, 0x888890, 0x8888e8
LOD = 0x907310
MISSING = 0xffffffff
ENTRIES = (ROOM_IN, ROOM_OUT, BULK, REPLACE, FLUSH, IN, COMPLETE, HALT, OUT,
           0x8b2aa0, 0x8b2d58, 0x8b2dd0, 0x882ad8, 0x8552e8, 0x855340, 0x855490,
           0x8558b0, 0x85c178, 0x85c100, 0x85c0a0, 0x827740, 0x827668, 0x8276c8,
           0x826a90, 0x87f998, 0x87fb68, 0x87fbd8, 0x86ec40, 0x86ec80, 0x86f160,
           0x86f2e8, 0x899430, 0x8994c0, 0x88abf0, 0x88acf8,
           0x8005d8, 0x800618, 0x800738, 0x800810, 0x800818, 0x800c78, 0x800d68,
           0x800d70, 0x800e28, 0x800ee0, 0x801128, 0x8011b0, 0x801218, 0x8014e0,
           0x8015d0, 0x801610, 0x889540, 0x8583a8, 0x89b390, 0x89b3e0, 0x89b408,
           0x89b470, 0x89b920, 0x89ba20, 0x809410)


@dataclass(frozen=True)
class Static:
    offset: int
    key: int
    placement: tuple
    rgba: tuple


def catalogue(data):
    """Verify zone 0's static table, room ownership and directory dependencies."""
    _, _, rows, _ = resources(data)
    table = object_at(data, DIRECTORY)[3]
    directory = {key:(off, size) for off,size,key in
                 struct.iter_unpack('<QII', data[DIRECTORY+16:table])}
    count, = struct.unpack_from('<I', data, table+12)
    check(len(directory)==rows and object_at(data,table)==(0x32c0,0,0,table+16+24*count),
          'zone static directory')
    room_data, types = {}, {}
    for i in range(count):
        start, size, light, length = struct.unpack_from('<QIQI', data, table+16+24*i)
        if start == (1<<64)-1:
            check(size==0, 'empty static data')
            continue
        end = start+size
        check(object_at(data,start)==(0x3270,0,2,end), 'room actors')
        check(object_at(data,start+12)==(0x3280,0,0,start+28) and
              struct.unpack_from('<I',data,start+24)[0]==i, 'owner')
        n = (size-40)//48
        check(object_at(data,start+28)==(0x6040,0,n,end) and size==40+48*n, 'actor array')
        records = []
        for pos in range(start+40,end,48):
            check(object_at(data,pos)==(0x6000,2,0,pos+48), 'actor')
            key,*values = struct.unpack_from('<I7f4B',data,pos+12)
            records.append(Static(pos,key,tuple(values[:7]),tuple(values[7:])))
            off, length = directory[key]
            kind, _, _, limit = object_at(data,off)
            key_pos = off + (12 if kind==0x2e00 else 24)
            check(limit==off+length and struct.unpack_from('<I',data,key_pos)[0]==key,'sprite extent/key')
            types[key] = kind
        room_data[i] = records
    return directory, table, count, room_data, types


class StaticEE(LifetimeEE):
    """Selected original entry points, controlled async loader and file I/O."""
    def __init__(self, evidence, world, data, capacity=64):
        super().__init__(evidence,world,capacity,16)
        check(max(self.rooms.values())+120<PARSER and capacity<=64, 'fixture layout')
        self.words.update({a:evidence.read(a) for f in ENTRIES
                           for a in range(f, evidence.starts[bisect_right(evidence.starts,f)],4)})
        self.data, self.file_stack = data, []
        self.services = Counter()
        self.heap, self.allocs, self.deleted = 0xc0000, set(), []
        self.requests, self.released, self.ready = [], [], set()
        self.fail_release = False
        table = object_at(data,DIRECTORY)[3]
        self.mem[DIR:DIR+table-DIRECTORY-16] = data[DIRECTORY+16:table]
        for p,v in ((ZONES+0x5c,world.zones[0].room_count),(ZONES+0x64,(table-DIRECTORY-16)//16),
                    (ZONES+0x68, DIR),(PARSER+0x18,SCENE),(PARSER+0x1c,ZONES),(PARSER+0x24,FILE),
                    (PARSER,1),(PARSER+0x20,DICT),(SCENE+0x4b9c,DICT),
                    (STREAM+4,SCENE),(STREAM+8,DICT),(STREAM+0x18,0x1900),
                    (STREAM+0x1c,5),(SCENE+0x454,QUEUE)):
            self.store(p,v)
        struct.pack_into('<5i',self.mem,DICT,0,64,NODES,0,1)
        struct.pack_into('<6i',self.mem,SCENE+0x3e4,0,16,SLOTS,0,-1,-1)
        for i in range(1,64):
            self.store(NODES+28*i+4, i+1 if i<63 else -1)
        for i in range(16):
            self.store(SLOTS+12*i+4, i+1 if i<15 else -1)
        for room in self.rooms.values():
            self.store(room+0x38,-1)

    def service(self,pc,r,f):
        a,b,c,d = r[4:8]
        r[2] = 0
        if pc in READ or pc in (0x8073a8,0x8076c8,0x806630,0x806650):
            RoomEE.service(self,pc,r,f)
        elif pc==0x807bb0:
            check(a==FILE and self.pos+8<=self.file_stack[-1][3], 'file offset')
            self.store(b,struct.unpack_from('<Q',self.data,self.pos)[0],8)
            self.pos+=8
        elif pc==0x807df8:
            size,=struct.unpack_from('<H',self.data,self.pos)
            self.pos+=2
            check(a==FILE and size<c and self.pos+size<=self.file_stack[-1][3], 'string')
            self.mem[b:b+size]=self.data[self.pos:self.pos+size]
            self.store(b+size,0,1)
            self.pos+=size
        elif pc==0x8e0ad8 or (pc==0x8e0938 and a in (0x70,0xc8)):
            check(0<a<=0x10000 and self.heap+a<0x1f0000, 'heap')
            r[2]=self.heap
            self.allocs.add(self.heap)
            self.heap+=(a+15)&~15
        elif pc in (0x8e0a60,0x8e08c0) and a in self.allocs:
            self.allocs.remove(a)
            self.deleted.append(a)
        elif pc in (0x86c4f0,0x86c520):
            check((a,b)==(0x1900,5),'loader')
            self.requests.append((None,c,d) if pc==0x86c4f0 else (c & MISSING,d,r[8]))
            r[2]=len(self.requests)
        elif pc==0x86c6b8:
            r[2]=int(b in self.ready)
        elif pc==0x86c6d8:
            check((a,c)==(0x1900,SCENE),'release')
            self.released.append(b)
            if self.fail_release:
                r[2]=-1
        else:
            super().service(pc,r,f)

    def parse(self,entry,start,*args):
        self.pos=start
        check(self.run(entry,PARSER,*args,step_limit=1500000)==0 and not self.file_stack and
              self.pos==object_at(self.data,start)[3],'parse')

    def lod(self,off):
        check(object_at(self.data,off)[0]==0x2a00 and object_at(self.data,off+12)[0]==0x2a10,
              'LOD sprite')
        index=self.run(0x87f998,SCENE,7,1)
        check(index>=0,'sprite creation')
        ptr=self.read(SLOTS+12*index)
        check(self.read(ptr+0x3c)==LOD,'LOD table')
        self.mem[ptr+8:ptr+32]=self.data[off+28:off+52]
        self.run(0x8166b0,ptr+32,ptr+8)
        key=struct.unpack_from('<I',self.data,off+24)[0]
        check(self.run(0x8005d8,DICT,ptr,key,0,index)==0,'dictionary insertion')
        return index,ptr



@dataclass
class Binding:
    """Reconstructed per-actor state, with loader and placement as explicit inputs."""
    flags: int = 12
    slot: int = -1
    ticket: int = -1
    parent: int = -1
    queued: bool = False

    def request(self,ticket):
        if self.ticket==-1:
            self.ticket=ticket
        return -1 if self.ticket<0 else 0

    def release_ticket(self,ok=True):
        if self.ticket!=-1 and not ok:
            return -1
        self.ticket=-1
        return 0

    def attach(self,index,clone=None):
        self.slot=index
        if clone is not None:
            self.parent=index
            self.slot=clone

    def complete(self):
        self.flags &= ~4
        self.queued=True

    def placed(self,status):
        if status>=0:
            self.flags &= ~4
            self.queued=False
        return status

    def compare(self,m,i):
        a=actor(i)
        check((m.read(a+0x40),m.read(a+0x60),m.read(a+0x68))==
              (self.flags,self.slot & MISSING,self.ticket & MISSING),'binding')
        if self.slot>=0:
            ptr=m.read(SLOTS+12*self.slot)
            check(m.read(ptr+0x38)==self.parent & MISSING, 'parent')
        queue=[m.read(QUEUE+4*j) for j in range(m.read(SCENE+0x44c))]
        check((a in queue)==self.queued,'deferred membership')


class PlacementModel:
    """Host counterpart using reconstructed C transforms and BSP traversal."""
    def __init__(self, lib, world, records, capacity):
        from tools.scene_compare import state
        self.lib = lib
        self.state = state(lib, world, max(16,capacity), len(records))
        if capacity==1:
            self.state.links[0].next=-1  # Reserve extra nodes for the retry experiment.
        for i,record in enumerate(records):
            pose = self.state.actors[i]
            pose.location[:] = record.placement[:3]
            pose.hpr[:] = record.placement[3:6]
            pose.scale = record.placement[6]
            check(lib.eqoa_scene_proxy(self.state, i)==0, 'proxy allocation')

    def replace(self, index, box):
        from tools.scene_compare import F
        return self.lib.eqoa_scene_update(self.state, index, (F*6)(*box))

    def compare(self, m, full=()):
        from tools.scene_compare import chain
        s = self.state
        check(chain(s, s.all)==m.records(), 'host room links')
        for i in range(s.actor_count):
            check(chain(s,s.actors[i].rooms,'_room')==m.chain(actor(i)+0x98,8), 'actor links')
            if i in full:
                check(bytes(s.actors[i].matrix)==m.mem[actor(i):actor(i)+64] and
                      bytes(s.actors[i].sphere)==m.mem[actor(i)+0x88:actor(i)+0x98], 'transform')
        return m.records()


def compare_record(m,i,rec):
    a = actor(i)
    check(m.read(a+0x40)==12 and m.read(a+0x64)==rec.key and
          m.mem[a+0x44:a+0x60]==struct.pack('<7f', *rec.placement), 'static placement')
    factor, = struct.unpack('<f',struct.pack('<I',0x3b808081))
    check(m.mem[a+0x70:a+0x80]==struct.pack('<4f', *(v*factor for v in rec.rgba)), 'static color')
    check(all(m.read(a+k)==MISSING for k in (0x60,0x68,0x6c)), 'proxy sentinels')


def room_trial(m,lib,world,directory,table,records,streamed):
    room=m.rooms[0,10]
    start=records[0].offset-40
    keys=list(dict.fromkeys(rec.key for rec in records))
    model=PlacementModel(lib,world,records,64)
    def pump():
        check(m.run(ROOM_IN,ZONES,10,STREAM)==0, 'room pump')

    if streamed:
        m.parse(0x8558b0,table,ZONES+0x6c)
        # The packed 24-byte records expand to aligned 32-byte runtime slots.
        count=m.read(ZONES+0x6c)
        check(count==world.zones[0].room_count, 'table count')
        base=m.read(ZONES+0x70)
        for i in range(count):
            for j in (0,1):
                dst=base+32*i+16*j
                src=table+16+24*i+12*j
                check(m.mem[dst:dst+12]==m.data[src:src+12], 'expanded row')
        pump()
        pump()
        check(m.requests==[(None,start,40+48*len(records))] and m.read(room+0x38)==1,'room pending')
    m.parse(0x8552e8,start)
    check(m.handles()==[actor(i) for i in range(len(records))] and
          m.read(room+0x3c)==len(records),'actor list')
    for i,rec in enumerate(records):
        check(m.read(m.read(room+0x40)+4*i)==actor(i), 'room handle')
        compare_record(m,i,rec)
    before=model.compare(m)
    if streamed:
        m.ready.add(1)
        pump()
        pump()
        check(m.read(room)==8 and m.requests[1:]==[(r.key,*directory[r.key]) for r in records],
              'pending requests')
        check([m.read(actor(i)+0x68) for i in range(len(records))]==[2,3,4,5],'actor tickets')

    pool={}
    def bind(key):
        index,ptr=m.lod(directory[key][0])
        check(index==len(pool), 'pool insertion')
        pool[key]=ptr

    def place(i):
        box=struct.unpack_from('<6f',m.data,directory[records[i].key][0]+28)
        check(model.replace(i,box)==0,'host replace')

    if streamed:
        bind(keys[0])
        pump()
        check(m.read(actor(0)+0x40)==12 and m.read(actor(0)+0x60)==0 and
              m.read(room)==8 and m.read(SCENE+0x44c)==0,'partial availability')
        model.compare(m)
        for key in keys[1:]:
            bind(key)
        pump()
        check(m.read(room)==0x38 and m.released==[1,2,3,4,5], 'ready')
        check(m.read(SCENE+0x44c)==4 and all(m.read(QUEUE+i*4)==actor(i)
              and m.read(actor(i)+0x40)==8 for i in range(4)), 'deferred queue')
        model.compare(m)
        check(m.run(FLUSH,SCENE)==0 and m.read(SCENE+0x44c)==0,'flush')
        for i in range(4):
            place(i)
    else:
        # A missing key interrupts the scan. A retry skips completed actors.
        for j,key in enumerate(keys):
            bind(key)
            check(m.run(BULK,SCENE,ZONES)==(-1 if j+1<len(keys) else 0),'dictionary miss')
            for i,rec in enumerate(records):
                if rec.key==key:
                    place(i)
                check(m.read(actor(i)+0x40)==(8 if rec.key in pool else 12),'bulk flags')
            model.compare(m)
        check(m.run(BULK,SCENE,ZONES)==0,'skip complete')
    for i,rec in enumerate(records):
        check(m.read(actor(i)+0x60)==keys.index(rec.key) and
              m.read(actor(i)+0x68)==MISSING, 'resident')
    refs=[m.read(p+4) for p in pool.values()]
    check(refs==[1+sum(r.key==k for r in records) for k in keys], 'shared references')
    after=model.compare(m,range(4))
    check(m.run(ROOM_OUT,ZONES,10,STREAM)==0 and not m.records() and not m.handles() and
          not m.read(room) and not m.read(room+0x3c,8), 'unload')
    for i,p in enumerate(pool.values()):
        check(m.read(p+4)==1 and m.run(0x87fc18,SCENE,i)==0 and p in m.deleted,'final release')
    check(not m.read(DICT) and not m.read(SCENE+0x3e4),'pool cleared')
    return dict(steps=m.steps,requests=m.requests,returned=m.released,
                proxy=before,placed=after,refs=refs)


def copy_trial(m,lib,world,rec,off,mode,capacity):
    model=PlacementModel(lib,world,[rec],capacity)
    binding=Binding()
    m.pos=rec.offset
    a=m.run(0x855490,PARSER)
    check(a==actor(0) and not m.file_stack, 'audio proxy')
    compare_record(m,0,rec)
    before=model.compare(m)
    binding.compare(m,0)
    if mode=='stream':
        check(m.run(IN,SCENE,a,ZONES,STREAM)==binding.request(1), 'request')
        binding.compare(m,0)
        check(m.run(HALT,SCENE,a,STREAM)==binding.release_ticket() and m.released==[1],'halt')
        binding.compare(m,0)
        check(m.run(IN,SCENE,a,ZONES,STREAM)==binding.request(2), 'retry')
        binding.compare(m,0)
    # ParseStreamAudioSpriteObj receives an already-open object.
    m.pos=off+12
    m.file_stack.append(object_at(m.data,off))
    check(m.run(0x8583a8,PARSER)==0 and not m.file_stack, 'audio parser')
    source=m.read(SLOTS)
    binding.attach(0,1)
    if mode=='stream':
        m.fail_release=True
        check(m.run(IN,SCENE,a,ZONES,STREAM)==binding.release_ticket(False),'ticket failure')
        binding.compare(m,0)
        m.fail_release=False
        check(m.run(HALT,SCENE,a,STREAM)==binding.release_ticket(), 'release retry')
        binding.compare(m,0)
        check(m.run(COMPLETE,SCENE,a,STREAM)==0, 'queue')
        binding.complete()
        binding.compare(m,0)
        model.compare(m)
        status=m.run(FLUSH,SCENE)
        check(m.read(SCENE+0x44c)==int(status<0), 'queue retention')
    else:
        status=m.run(REPLACE,SCENE,a,0)
        check(m.read(a+0x40)==(12 if status<0 else 8),'proxy bit')
    copy=m.read(SLOTS+12)
    check(m.read(a+0x60)==1 and m.read(copy+0x38)==0 and m.read(copy)==0 and
          m.read(source+4)==2 and m.read(copy+4)==1, 'copy ownership')
    size,=struct.unpack_from('<H',m.data,off+40)
    check(m.mem[source+8:source+0x38]==m.mem[copy+8:copy+0x38] and
          m.mem[source+0x40:source+0x49+size]==m.mem[copy+0x40:copy+0x49+size] and
          m.mem[copy+0x48:copy+0x49+size]==m.data[off+42:off+42+size]+bytes(1),'copy fields')
    box=struct.unpack_from('<6f',m.data,off+16)
    check(status==binding.placed(model.replace(0,box)), 'update result')
    binding.compare(m,0)
    after=model.compare(m,[0])
    result=dict(steps_to_update=m.steps,mode=mode,capacity=capacity,proxy=before,placed=after,
                status=status,flags=m.read(a+0x40),queue=m.read(SCENE+0x44c))
    if status==0:
        # Drop the external reference first to force recursive final release.
        check(m.run(0x87fc18,SCENE,0)==0 and m.release(a)>=0 and
              m.deleted==[source,copy], 'parent before child')
    elif mode=='direct':
        check(m.run(OUT,SCENE,a,STREAM)==0 and m.records()==before and
              m.release(a)>=0 and m.run(0x87fc18,SCENE,0)==0 and
              m.deleted==[copy,source], 'recover partial placement')
    else:
        # Failed flush leaves a live queued actor. Provide space and retry.
        m.free.extend(0x5000+32*i for i in range(1,16))
        model.state.available=1
        check(m.run(FLUSH,SCENE)==binding.placed(model.replace(0,box))==0,'retry')
        binding.compare(m,0)
        result['retry']=model.compare(m,[0])
        # The first retry suppresses both stamped rooms, including the failed allocation.
        check(m.run(0x8878b8,SCENE,a)==model.replace(0,box)==0,'new stamp')
        result['next_update']=model.compare(m,[0])
        check(m.run(OUT,SCENE,a,STREAM)==0 and m.release(a)>=0 and
              m.run(0x87fc18,SCENE,0)==0,'release after retry')
    check(not m.records() and not m.handles() and not m.allocs and not m.read(DICT)
          and not m.read(SCENE+0x3e4),'final cleanup')
    return result



def verify():
    from tools.scene_compare import library
    evidence, world, data = Evidence(), load_world(), LAVA.read_bytes()
    directory, table, count, rooms, types = catalogue(data)
    records=rooms[10]
    rec=next(r for group in rooms.values() for r in group if types[r.key]==0x2e00)
    reached=set()
    def machine(capacity=64):
        m=StaticEE(evidence,world,data,capacity)
        m.visited=reached
        return m

    report=dict(file="DATA2/LAVASTM.ESF",zone=0,table=table,room_count=count,
                populated=len(rooms),placements=sum(map(len,rooms.values())),
                distinct_keys=len(types),key_types={hex(k):v for k,v in Counter(types.values()).items()},
                copy_actor=rec.offset,copy_key=hex(rec.key),copy_sprite=directory[rec.key][0])
    with library() as lib:
        for streamed in (False,True):
            report['streamed' if streamed else 'bulk']=room_trial(
                machine(),lib,world,directory,table,records,streamed)
        report['copy']=[copy_trial(machine(capacity),lib,world,rec,directory[rec.key][0],mode,capacity)
                        for mode in ('direct','stream') for capacity in (64,1)]
    check(report['bulk']['placed']==report['streamed']['placed'],'two replacement paths')
    report['entry_points']=[f'{entry:08x}' for entry in sorted(reached.intersection(ENTRIES))]
    report['unique_linked_words']=len(reached)
    index=['room,ordinal,actor_offset,key,sprite_kind,sprite_offset,sprite_size']
    for room,group in rooms.items():
        for i,r in enumerate(group):
            start,size=directory[r.key]
            index.append(f'{room},{i},{r.offset},{r.key:08x},{types[r.key]:04x},{start},{size}')
    return report,'\n'.join(index)+'\n'


def outputs(write=False):
    report,index=verify()
    for name,value in [('static_actor.json',json.dumps(report,indent=2,sort_keys=True)+'\n'),
                       ('static_actor_index.csv',index)]:
        path=ROOT/'analysis'/name
        if write and not path.exists():
            with path.open('xb') as f:
                f.write(value.encode('ascii'))
        check(path.read_bytes()==value.encode('ascii'), 'changed evidence '+name)
    return report


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true',help='create absent reports')
    result=outputs(parser.parse_args().write)
    print(result['placements'],'static placements,',result['unique_linked_words'],'linked words')
