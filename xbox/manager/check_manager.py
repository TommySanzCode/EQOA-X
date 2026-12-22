# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exercise the shipped desktop manager against a disposable, private loopback host."""
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import tempfile
import traceback
import zipfile

from profiles import Profiles,configure,load_settings,require,sha
from runtime import World
import gm


def verify(payload, report, seed=None):
    steps=[]
    result={'passed':False,'checks':steps}
    path=Path(report).resolve()
    with path.open('x',encoding='utf8') as out:
        try:
            with tempfile.TemporaryDirectory(prefix='EQX-test-') as d:
                store=Profiles(Path(d)/'Application data',payload,isolated=False)
                store.fetch(seed)
                require(store.ready(),'Seed not verified')
                steps.append('database checksum')
                broken=Path(d)/'bad.db'
                broken.write_bytes(b'incomplete')
                try:
                    store.fetch(broken)
                    raise AssertionError('Bad starter accepted')
                except ValueError:
                    require(store.ready(),'Import damaged existing seed')
                steps.append('bad seed rejected without replacing cached database')
                p=store.create("Home")
                settings=load_settings(p)
                settings.update(bind='127.0.0.1',port=33744,lan_discovery=False,weather=False,
                                players=6,quest_xp_pct=200,start_tunar=45)
                configure(p,settings,False)
                with socket.socket() as guard:
                    guard.bind(('127.0.0.1',33744))
                    guard.listen(1)
                    try:
                        store.prepare(p)
                        raise AssertionError('occupied port')
                    except ValueError as e:
                        require('33744' in str(e),str(e))
                steps.append('occupied Xbox port refused')
                # No visible dialogs and no user profile. Exercise the actual Tk widget construction.
                from server_manager import Manager
                import tkinter as tk
                root=tk.Tk()
                root.withdraw()
                app=Manager(root,store,auto=False)
                for tab in app.views:
                    app.show(tab)
                    root.update_idletasks()
                require(app.current['quest_xp_pct']==200 and not app.current['weather'],'Settings not saved')
                steps.append('desktop views and configuration')
                app.show('Settings')
                for section in app.groups:
                    app.section(section)
                    root.update_idletasks()
                require(app.inputs['custom_classes'].instate(['disabled']), 'Totemcaller needs additional races')
                require(app.current['map_shortcut'] and app.current['map_quest_markers'], 'Missing new profile defaults')
                changed=('open_races','custom_classes','skin_shades','tattoos','all_classes','mob_details','coach_sign_all')
                for name in changed:
                    app.inputs[name].invoke()
                app.inputs['vanilla_ui'].invoke()
                require(app.inputs['mob_details'].instate(['disabled']),'Restricted server offers remain active')
                require(app.inputs['map_quest_markers'].instate(['disabled']), 'Map UI restriction not applied')
                app.inputs['vanilla_ui'].invoke()
                require(not app.inputs['mob_details'].instate(['disabled']),'Offer did not unlock')
                app.vars['quest_markers'].set('all')
                app.inputs['map_shortcut'].invoke()
                app.inputs['map_quest_markers'].invoke()
                require(app.inputs['quest_marks_below'].instate(['disabled']), 'Map range active with markers disabled')
                require(app.dirty and app.save() and not app.dirty,'Profile editor did not save')
                require(all(app.current[k] for k in changed)
                        and app.current['quest_markers']=='all','Creation or quality-of-life settings lost')
                require(not app.current['map_shortcut'] and not app.current['map_quest_markers'], 'Lost map settings')
                steps.append('character creation, UI restrictions and saved gameplay settings')
                w=World(store,p,lambda s:None)
                try:
                    w.start()
                    require(not w.command('online_players')['players'],'Nonempty world')
                    steps.append('Xbox listener and GM service ready')
                    try:
                        gm.request(w.endpoint,secrets.token_hex(32),'online_players')
                        raise AssertionError('Unauthenticated GM request succeeded')
                    except RuntimeError:
                        steps.append('invalid GM session denied')
                    account=w.command('create_account',username='ProfileTest',password=secrets.token_hex(12))
                    require(account['accountid']>0,'Failed to create account')
                    require(w.command('quest_list',limit=2)['quests'],'No quests')
                    require(w.command('query_rows',table='npcs')['total']>0,'No NPCs')
                    snap=w.backup()
                    steps.append('account, quests, NPCs and live backup')
                    try:
                        store.create('Locked',p,True)
                        raise AssertionError('Live import accepted')
                    except ValueError as e:
                        require('in use' in str(e),str(e))
                    steps.append('locked profile protected')
                finally:
                    w.stop()
                    root.destroy()
                steps.append('clean save and shutdown')
                identity=sha(p/'save/server-identity.bin')
                restored=store.create('Restored',snap)
                require(sha(restored/'save/server-identity.bin')==identity,'Restored identity changed')
                require(load_settings(restored)==app.current,'Restored profile rules changed')
                clone=store.create('Private copy',p,True)
                require(not (clone/'save/server-identity.bin').exists(),'Test copy inherited server identity')
                store.create('Editor snapshot',p,True,next((p/'backups').glob('*.db')))
                steps.append('private ZIP restore, clone and GM snapshot restore')
                store.seed.unlink()
                w=World(store,restored,lambda s:None)
                try:
                    w.start()
                    rows=w.command('query_rows',table='accountinfo',search='ProfileTest')['rows']
                    require(len(rows)==1 and rows[0]['accountid']==account['accountid'],'Missing restored account')
                    require(sha(restored/'save/server-identity.bin')==identity,'Identity changed on restart')
                    steps.append('restarted without starter database and recovered account')
                finally:
                    w.stop()
                result['passed']=True
        except BaseException:
            result['error']=traceback.format_exc()
            raise
        finally:
            json.dump(result,out,indent=2)
