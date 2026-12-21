"""Independent VIScene radial streaming decisions for a loaded zone."""
from .portal import side, f
from .scene_disc import LEAF, MASK, NODE
from dataclasses import dataclass
from .room_trace import check


def visit(tree, point, radius):
    """Yield near-side BSP leaves first. An exact split visits the minus side first."""
    todo = [0 if tree.nodes else LEAF]
    while todo:
        token = todo.pop()
        i = token & MASK
        if token & LEAF:
            yield i
            continue
        *plane, plus, minus = NODE.unpack_from(tree.nodes, i*24)
        distance = side(point, plane)
        if distance > 0:
            if distance <= radius:
                todo.append(minus)
            todo.append(plus)
        else:
            if distance >= -radius:
                todo.append(plus)
            todo.append(minus)


def squared(point, box):
    d = 0.
    for v, lo, hi in zip(point, box[:3], box[3:]):
        delta = f(max(lo-v, v-hi, 0.))
        d = f(d+f(delta*delta))
    return d


def classify(zone, rooms, point, radius, inner, outer, loaded=()):
    result = {}
    targets = zone.tree.targets()
    for i in visit(zone.tree,point,radius):
        index = targets[i]
        if index in result:
            continue
        d = squared(point, rooms[index].bounds)
        if index in loaded:
            action = 'out' if d>f(outer*outer) else 'keep'
        else:
            action = 'in' if d<f(inner*inner) else 'halt'
        result[index] = (action,d)
    return result


@dataclass
class Request:
    handle: int
    references: int = 0
    state: int = 0


def aligned(pos, size):
    start = pos & ~2047
    return start, (pos+size-start+2047)&~2047


class Scheduler:
    """Room-key subset with a shared palette and unique sprite keys.

    A completed loader transaction owns one reference until its last user
    releases the ticket. A room pins its own palette while waiting for a sprite.
    """
    def __init__(self, rooms, keys, targets):
        self.rooms = rooms
        self.keys = keys
        self.targets = targets
        self.palette = rooms[targets[0]].palette
        check(all(rooms[i].palette == self.palette for i in targets), "shared palette")
        self.pending = {i:{} for i in targets}
        self.loaded = set()
        self.pins = set()
        self.requests = {}
        self.objects = {}
        self.free_tickets = list(reversed(range(32)))
        self.free_sprites = list(reversed(range(8)))

    @property
    def palette_refs(self):
        ticket = self.requests.get(self.palette)
        return len(self.objects)+len(self.pins)+int(ticket is not None and ticket.state==3)

    def request(self, i, key):
        if key in self.pending[i]:
            return
        self.events.append(('load',key,*self.keys[key]))
        if key not in self.requests:
            self.requests[key] = Request(self.free_tickets.pop())
        req = self.requests[key]
        req.references += 1
        self.pending[i][key] = req.handle

    def release(self, i):
        self.pins.discard(i)
        for key, handle in self.pending[i].items():
            req = self.requests[key]
            self.events.append(('release',handle))
            req.references -= 1
            if not req.references:
                del self.requests[key]
                self.free_tickets.append(handle)
                if req.state==3 and key!=self.palette and i not in self.loaded:
                    self.free_sprites.append(self.objects.pop(key))
        self.pending[i].clear()

    def advance(self, decisions, ready):
        self.events = []
        for i,(action,_) in decisions.items():
            if i not in self.targets:
                check(action=='halt', "unmodeled room load")
                continue
            key = self.rooms[i].sprite
            if action=='out':
                self.loaded.remove(i)
                self.free_sprites.append(self.objects.pop(key))
            elif action=='halt':
                self.release(i)
            elif action=='in':
                available = self.palette_refs>0
                if not available:
                    self.request(i,self.palette)
                if key not in self.objects:
                    self.request(i,key)
                    if available:
                        self.pins.add(i)
                elif available:
                    self.loaded.add(i)
                    self.release(i)
        if not ready:
            return
        # Process may finish the active read and start one more in the same call.
        for key, req in self.requests.items():
            if req.state==1:
                self.events.append(('open',key))
                req.state = 3
                if key!=self.palette:
                    self.objects[key] = self.free_sprites.pop()
            elif req.state==0:
                self.events.append(('read',req.handle,*aligned(*self.keys[key])))
                req.state = 1
                break
