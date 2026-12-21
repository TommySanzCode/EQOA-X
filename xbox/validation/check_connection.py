"""Two fresh software clients on the isolated host_run.py loopback fixture only.

Duration is active time per client, excluding the shared three-second quiet interval.
The report omits names, login details, chat, positions and host identifiers.
"""
import argparse
import asyncio
import json
from pathlib import Path
import secrets
import time

from host_run import directory
from multiplayer import Client, u


class Probe(Client):
    async def tick(self):
        # The shared clock below owns all periodic traffic for both clients.
        pass

    def step(self, i):
        if self.fault:
            raise self.fault
        if not self.active or self.msg[136]:
            raise RuntimeError('Unexpected world exit')
        if i % 50 == 0:
            self.send(31, 'I', i + 1)
        if i % 100 == 0:
            # session.rs Game::input accepts self_id as the first of two u32s.
            self.target = self.id
            self.send(6, '2I', self.target, 0)
        x, y, z, heading = self.pos
        self.send(5, '5I19f', self.world, 3, 0, 0, self.target, x, y, z, heading,
                  0, 0, 0, 0, 0, 0, y, 0, 0, 0, 0, 0, 0, heading, 0)


def fresh(root, prefix):
    while True:
        name = prefix + ''.join(secrets.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(7))
        if not (root / (name + '.test-only')).exists():
            return Probe(root, name)


async def exercise(players, seconds, report):
    a, b = players
    await asyncio.gather(*(c.login(False) for c in players))
    if not all(c.report['created'] for c in players):
        raise RuntimeError('Expected fresh characters')
    await asyncio.gather(a.wait(lambda: b.name in a.actors, 'second peer'),
                         b.wait(lambda: a.name in b.actors, 'first peer'))
    loop = asyncio.get_running_loop()
    half = seconds * 5
    for phase in range(2):
        report['phase'] = 'recovery' if phase else 'steady'
        counts = [(len(c.msg[135]), len(c.msg[105])) for c in players]
        start = loop.time()
        for i in range(half):
            for c in players:
                c.step(phase * half + i)
            for c in players:
                await c.writer.drain()
            report['positions_each'] += 1
            await asyncio.sleep(max(0, start + (i + 1) / 10 - loop.time()))
        expected = list(range(1, (phase + 1) * half + 1, 50))
        for c, peer, (pop, full) in zip(players, (b, a), counts):
            await c.wait(lambda: len(c.msg[183]) >= len(expected), 'heartbeat replies', 3)
            if [u(raw) for raw in c.msg[183]] != expected:
                raise RuntimeError('Heartbeat mismatch')
            if not any(u(raw) >= 2 for raw in c.msg[135][pop:]):
                raise RuntimeError('Missing population update')
            if peer.name not in c.actors or len(c.msg[105]) <= full:
                raise RuntimeError('Missing fresh peer frame')
        if not phase:
            report['phase'] = 'quiet'
            paused = loop.time()
            await asyncio.sleep(3)
            report['quiet_seconds'] = round(loop.time() - paused, 3)
    report['phase'] = 'camp'
    await asyncio.gather(*(c.camp() for c in players))
    report.update(success=True, phase='complete')


async def main(root, seconds):
    if not __debug__:
        raise RuntimeError('Lab safety assertions must be enabled')
    directory(root)
    players = [fresh(root, prefix) for prefix in ('Ri', 'Va')]
    path = root / f'connection-{time.time_ns()}.json'
    report = dict(active_seconds=seconds, positions_each=0, success=False, phase='entry')
    start = time.monotonic()
    try:
        await asyncio.wait_for(exercise(players, seconds, report), seconds + 110)
    except Exception as error:
        report['error'] = type(error).__name__
        raise
    finally:
        await asyncio.gather(*(c.close() for c in players))
        report['elapsed'] = round(time.monotonic() - start, 3)
        report['clients'] = [dict(echoes=len(c.msg[183]), population=len(c.msg[135]),
                                  full=len(c.msg[105]), delta=len(c.msg[182]),
                                  camp=bool(c.report.get('camp'))) for c in players]
        path.write_text(json.dumps(report, indent=2) + '\n')
        print(path.name, report, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--seconds', type=int, default=130)
    args = parser.parse_args()
    if not 20 <= args.seconds <= 600:
        parser.error('Use 20 to 600 active seconds')
    asyncio.run(main(args.root.resolve(), args.seconds))
