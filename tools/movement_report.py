"""Synthetic movement fixtures. All comparisons use the existing linked EE image."""
from dataclasses import asdict
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.actor_motion import OUT, ZERO, check
from tools.movement import UP
from tools.movement_step import State, Input, StepWalk


def planes(*surfaces):
    """Deterministic test callback for oriented planes dot(n, xyz) = distance."""
    def sweep(a, b, radius):
        best = None
        for normal, d in surfaces:
            da = sum(i*j for i, j in zip(a, normal)) - d - radius
            db = sum(i*j for i, j in zip(b, normal)) - d - radius
            if da >= 0 > db:
                t = da/(da-db)
                if best is None or t < best[0]:
                    best = t, normal
        return best
    return sweep


GROUND = UP, 0.
WALL = (-1., 0., 0.), -1.5
RAMP = (-.28, .96, 0.), 0.
ROOM = planes(GROUND, WALL, ((0., 0., -1.), -1.8))
LOW = planes(GROUND, ((0., -1., 0.), -1.6))


def report():
    t = StepWalk()
    trials = []
    for name, sweep, target, flags, remote in (
            ('slide', planes(GROUND, WALL), (2., 0., 1.), 1, False),
            ('corner', ROOM, (2., 0., 2.), 1, False),
            ('clearance', LOW, (1., 0., 0.), 1, False),
            ('remote clearance', LOW, (1., 0., 0.), 1, True),
            ('ramp', planes(RAMP), (1.6, 0., 0.), 1, False),
            ('fall', planes(), (1., -.1, 0.), 0, False)):
        result = t.compare(ZERO, target, sweep, flags=flags, remote=remote)
        angles = t.compare_angles(.5, result.flags, result.normal)
        trials.append(dict(name=name, target=target, flags=flags, remote=remote,
                           queries=t.contacts.copy(), result=asdict(result), landscape=angles))
    state = State(position=(0., .08, 0.), velocity=(0., -2., 4.))
    command = Input(1., -.4, True, .25, .1)
    frames = []
    for ms in (96, 160, 250):
        state, landing, history = t.compare_process(state, ms, ROOM, cmd=command)
        queries = len(t.contacts)
        calls, blend = t.compare_sprite(state, landing, .75, True)
        frames.append(dict(elapsed=ms, state=asdict(state), landing=landing, sweeps=queries,
                           substeps=[s.position for s in history], animation_requests=calls,
                           blend=blend))
    return dict(scope='Synthetic planes and inputs. EE comparison at Move, Process and sprite '
                      'dispatch. Animation and blend callbacks stop at entry.',
                hashes=t.hashes, moves=trials, command=asdict(command), frames=frames,
                steps=t.m.steps, distinct_pcs=len(t.m.visited))


if __name__ == '__main__':
    doc = report()
    path = OUT/'movement.json'
    data = (json.dumps(doc, indent=2)+'\n').encode()
    if '--write' in sys.argv and not path.exists():
        path.write_bytes(data)
    check(data == path.read_bytes(), 'movement report changed')
    print(doc['steps'], 'EE steps,', doc['distinct_pcs'], 'distinct addresses')
