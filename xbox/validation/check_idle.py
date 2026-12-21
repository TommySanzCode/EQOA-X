"""Confirm idle expiry, typed notice and character re-entry on an isolated lab."""
import asyncio
from pathlib import Path
import sys
import time
import json
import secrets
from multiplayer import Client
from host_run import directory


async def main(root):
    if not __debug__:
        raise RuntimeError('Enable safety assertions')
    host=directory(root)
    name='Mi'+''.join(secrets.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(7))
    client=Client(root,name)
    try:
        await client.login(False)
        # The in-world actor handle is reallocated on every connection.
        cid=client.report['character_id']
        tick=client.tasks[1]
        tick.cancel()
        await asyncio.gather(tick,return_exceptions=True)
        start=time.monotonic()
        await asyncio.wait_for(client.tasks[0],102)
        elapsed=time.monotonic()-start
        assert 80<elapsed<101 and 'No Xbox updates received for 90 seconds' in str(client.fault)
        note=(host/'session-error.txt').read_text()
        assert 'no input for 90 seconds' in note and len(note)<320 and name not in note
        print('Expected idle notice and host diagnostic after',round(elapsed,1),'seconds',flush=True)
    finally:
        await client.close()
    await asyncio.sleep(2)
    client=Client(root,name)
    try:
        await client.login(True)
        assert client.report['character_id']==cid and not client.report['created']
        await client.camp()
        summary=dict(notice=True,report=True,quiet_seconds=round(elapsed,2),same_character=True,camped=True)
        (root/f'idle-{time.time_ns()}.json').write_text(json.dumps(summary,indent=2))
        print(summary)
    finally:
        await client.close()


if __name__=='__main__':
    asyncio.run(main(Path(sys.argv[1]).resolve()))
