# SPDX-License-Identifier: AGPL-3.0-or-later
"""Isolated Xbox protocol tests for creation offers, appearance, map flags and saves."""
import argparse
import asyncio
import contextlib
import sqlite3
import sys
import tempfile
from pathlib import Path

from profiles import Profiles, configure, load_settings
from runtime import World
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'validation'))
import multiplayer
from multiplayer import Client, rows, text, u

EMPTY=0xffffffff


class Tester(Client):
    def __init__(self,root,race,resume):
        super().__init__(root,{0:'Clariwen',6:'Myrinda',11:'Siltwind'}[race])
        self.race=race
        self.sex=int(race==6)
        self.resume=resume

    def send(self,k,fmt='',*args):
        if k==3 or (self.resume and k==2):
            self.tasks.append(asyncio.create_task(self.form(args[0] if k==2 else None)))
        else:
            super().send(k,fmt,*args)

    async def form(self,character):
        try:
            seen=0
            for _ in range(320):
                if len(self.msg[103])!=seen:
                    seen=len(self.msg[103])
                    self.send(51,'2I',0x58421403,0)
                    self.send(55,'2I',0x58421408,0x5842140d)
                    self.send(55,'2I',0x58421408,0x58421409)
                if (self.msg[197] and u(self.msg[197][-1],4)==seen
                        and self.msg[229] and u(self.msg[229][-1])==seen
                        and (self.race!=11 or self.msg[230] and len(self.msg[230][-1])>4
                             and u(self.msg[230][-1])==seen)
                        and (not character or self.msg[228] and u(self.msg[228][-1])==seen)):
                    choices=rows(self.msg[229][-1][4:],72)
                    if choices:break
                await asyncio.sleep(.025)
            else:raise AssertionError(('Catalog timeout',self.counts()))
            assert {u(o) for o in choices}==set(range(10))
            for race in range(10):
                for sex in range(2):
                    names=[text(o[32:]) for o in choices if u(o)==race and u(o,4)==sex]
                    designs=('Bands','Crest') if race==6 else ('Twin Marks','Chevron')
                    assert all(any(n.endswith(s) for n in names) for s in ('Off',*designs)),(race,sex,names)
                    assert sum(n.startswith('Skin ') for n in names)==12,(race,sex,names)
            self.steps=[EMPTY]*8
            if self.race==11:
                t=self.msg[230][-1][4:]
                assert len(t)==316 and u(t)==15 and text(t[52:84])=='Totemcaller' and u(t,16)&(1<<11)
                print('Totemcaller offered, standard class restrictions enabled')
            else:
                for row in range(8):
                    group=[o for o in choices if u(o)==self.race and u(o,4)==self.sex and u(o,8)==row]
                    if not group:continue
                    self.steps[row]=min(len(group)-1,2 if character else 1)
                    print(self.name,row,text(group[self.steps[row]][32:]),len(group),'options')
                assert sum(v not in (0,EMPTY) for v in self.steps)==2
            if character:
                # Class labels and appearance replies can be in later packets.
                for _ in range(100):
                    saved=next(r for r in rows(self.msg[228][-1][4:],48) if u(r)==character)
                    if (u(saved,12)==15 if self.race==11 else u(saved,8)==self.sex and u(saved,16)==1 and u(saved,20)==1):
                        break
                    await asyncio.sleep(.02)
                print('Roster details', [u(saved,i) for i in range(0,24,4)])
                if self.race==11:
                    assert u(saved,12)==15
                    super().send(2,'2I',character,0)
                else:
                    assert u(saved,4)==self.race and u(saved,8)==self.sex
                    assert [u(saved,16+i*4) for i in range(2)]==[1,1], 'Lost saved tattoo or skin on reselect'
                    self.send(52,'14I',character,seen,2,2,2,4,*self.steps)
            else:
                self.send(56,'15I24s9I',self.race,self.sex,int(self.race==0),15 if self.race==11 else 0,
                          2,2,2,4,3,3,3,3,3,3,2,self.name.encode(),seen,*self.steps)
        except Exception as e:
            self.fault=e


async def exercise(root,race,resume,shortcut,pins):
    c=Tester(root,race,resume)
    try:
        await c.login(resume)
        c.send(43,'2I',0x58421402,0)
        await c.receive(187,limit=6)
        c.send(45,'2I',0x58421403,1)
        rules=await c.receive(191,limit=6)
        assert bool(u(rules,8)&0x80000000)==shortcut, rules.hex()
        if pins:
            b=await c.receive(166,lambda b:u(b,4)==1 and len(b)>16,limit=9)
            markers=rows(b[16:],424)
            assert markers and len(markers)<=144
            print('Map shortcut',shortcut,'quest pins',len(markers))
        else:
            b=await c.receive(166,limit=6)
            assert len(b)==16 and (u(b,4),u(b,8),u(b,12))==(0,0,255)
            await asyncio.sleep(1)
            assert not any(u(b,4) or len(b)>16 for b in c.msg[166])
            print('Map shortcut',shortcut,'no quest pins')
        await c.camp()
    finally:
        await c.close()


def verify(payload,seed,case):
    with tempfile.TemporaryDirectory(prefix='EQX-options-') as d:
        # Use the test pair on 9735/10070. Leave the live manager's 29735/30070 untouched.
        store=Profiles(Path(d),payload,isolated=False)
        store.fetch(seed)
        p=store.create('Local Test')
        multiplayer.directory=lambda _:p
        base=load_settings(p)
        base.update(lan_discovery=False,port=30744,bind='127.0.0.1',open_races=case!='originals',
                    custom_classes=case!='originals',all_classes=False,skin_shades=True,tattoos=True)
        previous={}
        for resume in [False,True]:
            shortcut=not resume
            pins=not resume and case!='originals'
            configure(p,dict(base,map_shortcut=shortcut,map_quest_markers=not resume,vanilla_ui=case=='originals'),store.isolated)
            w=World(store,p,lambda s:None)
            try:
                w.start()
                if case!='originals':
                    asyncio.run(exercise(store.home,11,resume,shortcut,pins))
                if case!='totem':
                    asyncio.run(exercise(store.home,6,resume,shortcut,pins))
                    asyncio.run(exercise(store.home,0,resume,shortcut,pins))
            finally:
                w.stop()
            with contextlib.closing(sqlite3.connect(p/'save/world.db')) as db:
                if case!='originals':
                    r=db.execute("select race,tclass from characters where charname='Siltwind'").fetchone()
                    assert r==(11,15),r
                if case!='totem':
                    for name in ('Myrinda','Clariwen'):
                        looks=dict(db.execute("select part,value from charlook where serverid in (select serverid from characters where charname=?)",(name,)))
                        print(name,'saved appearance',looks)
                        assert {'skin','tattoo'}<=looks.keys() and (not resume or all(looks[k]!=previous[name][k] for k in ('skin','tattoo')))
                        previous[name]=looks
    print('PASS',case,'creation, session, camp, restart and persistence')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('payload',type=Path)
    ap.add_argument('seed',type=Path)
    ap.add_argument('--case',choices=('both','totem','originals'),default='both')
    a=ap.parse_args()
    verify(a.payload.resolve(),a.seed.resolve(),a.case)
