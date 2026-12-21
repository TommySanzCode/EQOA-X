"""Independent scalar model for VIZoneRoom records and VIZone portal recursion."""
from dataclasses import dataclass, field
from hashlib import sha256
import math
import struct

from .room_trace import LAVA, DIGEST, object_at, check
from .pose_oracle import bits, real

ROOM_TABLES = (8330720, 16988957)


@dataclass(frozen=True)
class Portal:
    target: int
    vertices: tuple
    plane: tuple


@dataclass(frozen=True)
class Room:
    offset: int
    sprite: int
    palette: int
    flags: int
    bounds: tuple
    portals: tuple


@dataclass
class Traversal:
    actors: list = field(default_factory=list)
    actor_planes: list = field(default_factory=list)
    sprites: list = field(default_factory=list)
    events: list = field(default_factory=list)
    volumes: list = field(default_factory=list)
    active: set = field(default_factory=set)
    depth: int = 1
    status: int = 0


def f(x):
    return real(bits(x))


def dot(v, n):
    a,b,c = (f(x*y) for x,y in zip(v,n))
    return f(f(a+b)+c)


def side(v, p):
    return f(dot(v,p)+p[3])


def normalize(v):
    length = f(math.sqrt(dot(v,v)))
    if not length:
        return (0., 0., 0.)
    inv = f(1/length)
    return tuple(f(e*inv) for e in v)


def portal_plane(points):
    """008b5df0 accumulates components and the centroid in on-disc order."""
    n, total = [0.]*3, [0.]*3
    last = points[-1]
    for cur in points:
        for i,j,k in ((0,1,2),(1,2,0),(2,0,1)):
            n[i] = f(n[i] + f(f(cur[j]-last[j])*f(cur[k]+last[k])))
            total[i] = f(total[i]+cur[i])
        last = cur
    n = normalize(n)
    center = tuple(f(x*f(1/len(points))) for x in total)
    return (*n, -dot(center,n) if any(n) else 0.)


def read_room(data, pos, count):
    kind, version, children, end = object_at(data,pos)
    check((kind,version,children)==(0x3240,2,0) and end>=pos+56, "expected version 2 room")
    sprite,palette,flags,*bounds,n,m = struct.unpack_from('<3I6f2I',data,pos+12)
    cursor = pos+56
    check(cursor+8*n+12*m == end, "bad room extent")
    portals = []
    for _ in range(n):
        check(cursor+8<=end, "missing portal header")
        size,target = struct.unpack_from('<2I',data,cursor)
        cursor += 8
        check(3<=size and cursor+12*size<=end and target<count, "bad portal")
        points = tuple(struct.iter_unpack('<3f', data[cursor:cursor+12*size]))
        portals.append(Portal(target,points,portal_plane(points)))
        cursor += 12*size
    check(cursor == end, "portal vertex count mismatch")
    return Room(pos,sprite,palette,flags,tuple(bounds),tuple(portals)),end


def read_table(data, parent):
    kind, version, count, end = object_at(data,parent)
    check((kind,version)==(0x3230,0), "room list")
    pos = parent+12
    rooms = {}
    for i in range(count):
        rooms[i],pos = read_room(data,pos,count)
    check(pos == end, "room list extent")
    return rooms


def lava_rooms(zone=0):
    data = LAVA.read_bytes()
    check(sha256(data).hexdigest()==DIGEST and zone in (0,1), "LAVASTM revision/zone")
    return read_table(data, ROOM_TABLES[zone])


def clip_polygon(points, planes):
    """0083bdc8 retains strictly negative distances and strict sign crossings."""
    for plane in planes:
        dest = []
        a = points[-1]
        da = side(a,plane)
        for b in points:
            db = side(b,plane)
            if da<0<db or db<0<da:
                t = f(da/f(da-db))
                dest.append(tuple(f(x+f(f(y-x)*t)) for x,y in zip(a,b)))
            if db<0:
                dest.append(b)
            a,da = b,db
        if not dest:
            return ()
        points = dest
    return tuple(points)


def outside(bounds, planes):
    for plane in planes:
        corner = [bounds[i+3 if plane[i]<0 else i] for i in range(3)]
        if side(corner,plane)>0:
            return True
    return False


def edge_plane(a,b,eye):
    # 008144c0 uses (eye-b) cross (b-a).
    u = [f(x-y) for x,y in zip(eye,b)]
    v = [f(x-y) for x,y in zip(b,a)]
    n = normalize([f(f(u[j]*v[k])-f(u[k]*v[j])) for j,k in ((1,2),(2,0),(0,1))])
    return (*n, -dot(a,n) if any(n) else 0.)


def volume(points,eye,plane,query,radius,forward,far):
    if query:
        cap = (*(-x for x in plane[:3]), -f(f(radius-side(eye,plane))+plane[3]))
    else:
        cap = far
    planes,vertices = [cap],[eye]
    last = points[-1]
    for cur in points:
        planes.append(edge_plane(last,cur,eye))
        diff = [f(x-y) for x,y in zip(cur,eye)]
        t = f(radius/dot(diff,plane if query else forward))
        vertices.append(tuple(f(x+f(y*t)) for x,y in zip(eye,diff)))
        last = cur
    return tuple(planes),tuple(vertices)


def traverse(rooms, start, eye, actors=None, query=False, radius=1000., planes=(),
             forward=(1.,0.,0.), far=(0.,0.,0.,-1.), block_world=False,
             loaded=None, actor_failure=None, world_result=0):
    """Walk with caller-supplied handles. Outputs are actor calls before actor-side tests.

    The render fixture chooses one limit for the camera projection and actor range.
    loaded supplies rooms with resident sprites, defaulting to all indexed sprites.
    """
    result = Traversal()
    actors = actors or {}
    eye,forward,far = (tuple(map(f,v)) for v in (eye,forward,far))
    planes = tuple(tuple(map(f,p)) for p in planes)
    radius = f(radius)
    emitted = set()

    def visit(index, top):
        room = rooms[index]
        if not query and outside(room.bounds,top):
            return True
        for j,p in enumerate(room.portals):
            edge = (index,j)
            distance = side(eye,p.plane)
            if edge in result.active or distance<0:
                continue
            near = not query and distance<f(.02)
            points = p.vertices if near else clip_polygon(p.vertices,top)
            if not points:
                continue
            world = bool(rooms[p.target].flags & 1)
            scoped = query or not world
            child = top
            if scoped:
                if not near:
                    child,verts = volume(points,eye,p.plane,query,radius,forward,far)
                    result.volumes.append((child,verts))
                    result.depth += 1
                result.active.add(edge)
                result.events.append(('enter',index,j))
            if world:
                if not block_world:
                    result.events.append(('world',result.depth))
                    if world_result<0 or (not query and world_result):
                        return False
            elif not visit(p.target,child):
                return False
            if scoped:
                if not near:
                    result.depth -= 1
                result.events.append(('leave',index,j))
                result.active.remove(edge)
        if not query:
            if index not in emitted and not room.flags & 2 and (loaded is None or index in loaded):
                result.sprites.append(index)
                result.events.append(('sprite',index))
                emitted.add(index)
            d = [max(0., f(lo-x), f(x-hi)) for x,lo,hi in zip(eye,room.bounds,room.bounds[3:])]
            if dot(d,d)>=f(radius*radius):
                return True
        for handle in actors.get(index,()):
            result.actors.append(handle)
            result.actor_planes.append(top)
            result.events.append(('actor',handle))
            if handle == actor_failure:
                return False
        return True
    if not visit(start,planes):
        result.status = -1
    return result

