# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exercise the profile's optional creation catalog and QoL offers over the Xbox protocol."""
import argparse
import asyncio
import contextlib
import sqlite3
import sys
import tempfile
from pathlib import Path

from profiles import Profiles, configure, load_settings, bank_mode_locked
from runtime import World

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'validation'))
import multiplayer
from multiplayer import Client, rows, text, u


class Creator(Client):
    def send(self,kind,fmt='',*args):
        if kind!=3:
            return super().send(kind,fmt,*args)
        self.tasks.append(asyncio.create_task(self.choose()))

    async def choose(self):
        try:
            seen=0
            for _ in range(400):
                if len(self.msg[103])!=seen:
                    seen=len(self.msg[103])
                    self.send(51,'II',0x58421403,0)
                    self.send(55,'II',0x58421408,0x58421409)
                if self.msg[197] and self.msg[208] and self.msg[209]:
                    catalog=self.msg[208][-1]
                    if (u(catalog)==u(self.msg[209][-1])==u(self.msg[197][-1],4)==seen
                            and len(self.msg[209][-1])>4):
                        break
                await asyncio.sleep(.02)
            else:
                raise AssertionError('No current creation catalog')
            offers={u(r):r for r in rows(catalog[8:],316)}
            assert set(offers)==set(range(10,33)) and u(catalog,4)==1
            print('Offered',len(offers),'races, all classes enabled,',
                  len(rows(self.msg[209][-1][4:],72)),'appearance choices',flush=True)
            race=offers[11]
            assert text(race[52:84])=='Hill Giant'
            # Choose a class that the usual mask excludes, with the default appearance.
            self.job=next(i for i in range(15) if not (u(race,12)&(1<<i)))
            self.send(56,'15I24s9I',11,0,u(race,8),self.job,0,0,0,0,3,3,3,3,3,3,2,
                      self.name.encode(),seen,*([0xffffffff]*8))
        except Exception as e:
            self.fault=e


async def play(root):
    c=Creator(root,'Loethan')
    try:
        await c.login(False)
        await c.receive(168,lambda b:u(b)&8)  # mob_details offered by the live world
        await c.camp()
        return c.job
    finally:
        await c.close()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('payload',type=Path)
    ap.add_argument('seed',type=Path)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix='EQX-creation-') as d:
        store=Profiles(Path(d),args.payload.resolve(),isolated=True)
        store.fetch(args.seed)
        profile=store.create('Local Test')
        opts=load_settings(profile)
        assert not any(opts[k] for k in ('open_races','all_classes','mob_details'))
        opts.update(open_races=True,all_classes=True,lan_discovery=False,port=30744,
                    bind='127.0.0.1',mob_details=True,quest_markers='all')
        configure(profile,opts)
        multiplayer.directory=lambda _:profile
        w=World(store,profile,lambda msg:None)
        try:
            w.start()
            job=asyncio.run(play(store.home))
        finally:
            w.stop()
        with contextlib.closing(sqlite3.connect(profile/'save/world.db')) as db:
            row=db.execute('SELECT race, tclass FROM characters WHERE charname=?',('Loethan',)).fetchone()
            assert row==(11,job),row
        assert bank_mode_locked(profile)
        print('PASS saved Hill Giant class',job,'and received creature detail offer')


if __name__=='__main__':
    main()
