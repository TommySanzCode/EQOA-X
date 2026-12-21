"""Scalar reconstruction of VIScene candidate selection, using host binary32.

All arguments use the same coordinate system. Caller supplies actor bounds
and top-of-stack planes. Apply the returned stamp before another room visit.
"""
from dataclasses import dataclass
from struct import Struct

_FLOAT = Struct('<f')


def _single(x):
    return _FLOAT.unpack(_FLOAT.pack(x))[0]


def _squares(v):
    x, y, z = (_single(a * a) for a in v)
    return _single(_single(x + y) + z)


def _distance2(a, b):
    return _squares(_single(_single(a[k]) - _single(b[k])) for k in range(3))


def _plane_distance(point, plane):
    x, y, z = (_single(_single(point[k]) * _single(plane[k])) for k in range(3))
    return _single(_single(_single(x+y)+z)+_single(plane[3]))


def sphere_culled(sphere, planes):
    """0083c160. A tangent sphere survives."""
    return any(_plane_distance(sphere, p) > _single(sphere[3]) for p in planes)


def box_culled(box, planes):
    """0083c060. Select each corner component by the sign of its coefficient."""
    for p in planes:
        corner = [box[k+3] if _single(p[k]) < 0 else box[k] for k in range(3)]
        if _plane_distance(corner, p) > 0:
            return True
    return False


def room_in_range(box, eye, radius):
    """0080b950 followed by strict range comparison at 008b1248."""
    nearest = [max(box[k], min(eye[k], box[k+3])) for k in range(3)]
    r = _single(radius)
    return _distance2(eye, nearest) < _single(r*r)


@dataclass
class Actor:
    handle: int
    flags: int
    position: tuple
    sphere: tuple
    stamp: int = -1
    distance: float = 100.0
    kind: int = 0
    sprite: int = 0


@dataclass(frozen=True)
class Decision:
    reason: str
    stamp: int
    distance2: float | None = None
    shadow: bool = False


def raster(actor, frame, eye, planes, shadow_limit2=0., shadow_count=0):
    """00885da0. Acceptance precedes model-view upload and virtual dispatch."""
    if (actor.stamp ^ frame) & 0xffffffff == 0:
        return Decision('duplicate', actor.stamp)
    if actor.flags & 5:
        return Decision('hidden_or_proxy', actor.stamp)
    d2 = _distance2(actor.position, eye)
    limit = _single(actor.distance)
    if not d2 < _single(limit*limit):
        return Decision('too_far', actor.stamp, d2)
    if sphere_culled(actor.sphere, planes):
        return Decision('clipped', actor.stamp, d2)
    shadow = actor.kind == 5 and d2 < _single(shadow_limit2) and shadow_count < 128
    return Decision('accepted', frame, d2, shadow)


def query(actor, frame, eye, planes, radius, filtered=False):
    """00886fb0. A clip rejection alone permits retry under another portal."""
    if (actor.stamp ^ frame) & 0xffffffff == 0:
        return Decision('duplicate', actor.stamp)
    if actor.flags & 4:
        return Decision('proxy', actor.stamp)
    if filtered:
        return Decision('filtered', frame)
    d2 = _distance2(actor.position, eye)
    r = _single(radius)
    if not d2 < _single(r*r):
        return Decision('too_far', frame, d2)
    if sphere_culled(actor.sphere, planes):
        return Decision('clipped', actor.stamp, d2)
    return Decision('accepted', frame, d2)


def query_nearest(actors, frame, eye, planes, radius, limit, reject=None):
    """Return ordered handles and new stamps for a sequence of visits.

    Equal distances retain input order. Rejected proxies and duplicates
    bypass the virtual filter, which is assumed here to have no side effects.
    """
    if limit < 0:
        raise ValueError('negative query capacity')
    entries, stamps = [], {}
    for actor in actors:
        prev = stamps.get(actor.handle, actor.stamp)
        if (prev ^ frame) & 0xffffffff == 0:
            continue
        filtered = not actor.flags & 4 and reject is not None and reject(actor)
        result = query(actor, frame, eye, planes, radius, filtered)
        stamps[actor.handle] = result.stamp
        if result.reason == 'accepted':
            entries.append((result.distance2, actor.handle))
    return [h for _, h in sorted(entries, key=lambda e: e[0])[:limit]], stamps

