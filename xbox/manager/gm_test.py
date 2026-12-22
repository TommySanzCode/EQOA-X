# SPDX-License-Identifier: AGPL-3.0-or-later
"""Live manager integration check with disposable loopback profile and test ports."""
import argparse
import json
import os
from pathlib import Path
import queue
import secrets
import shutil
import subprocess
import tempfile
import threading
import time

from gm import request


def widgets(endpoint,token):
    # Construct each desktop view without showing a window or committing edits.
    import gm
    root=gm.tk.Tk()
    root.withdraw()
    gm.ttk.Style(root).theme_use("clam")
    fail=[]
    root.report_callback_exception=lambda cls,exc,tb: fail.append(exc)
    previous=gm.messagebox.showerror
    gm.messagebox.showerror=lambda title,msg,**kw: fail.append(RuntimeError(msg))
    try:
        dialog=gm.open_console(root,endpoint,token,print)
        dialog.withdraw()
        def wait():
            limit=time.monotonic()+35
            while dialog.pending and not fail:
                if time.monotonic()>limit:raise RuntimeError("Desktop request timed out")
                root.update()
                time.sleep(.01)
            if fail:raise fail[0]
        wait()
        for name in gm.SECTIONS:
            dialog.navigate(name)
            wait()
            if name=="quests":
                dialog.gridview.selection_set("0")
                dialog.quest()
                wait()
                editor=next(w for w in dialog.winfo_children() if isinstance(w,gm.QuestEditor))
                editor.withdraw()
                for k in ("rules","travel",0,"main"):editor.activate(k)
                editor.add()
                editor.move(-1)
                editor.close()
            if name in gm.ROW_FIELDS and dialog.records:
                dialog.gridview.selection_set("0")
                dialog.edit_row()
                edit=next(w for w in dialog.winfo_children() if isinstance(w,gm.tk.Toplevel))
                edit.withdraw()
                edit.destroy()
        if fail:raise fail[0]
        print("All desktop GM sections, row forms and quest navigation passed")
    finally:
        gm.messagebox.showerror=previous
        root.destroy()


def check(endpoint, token, home, full):
    def call(op, **kw):
        return request(endpoint, token, op, kw)
    def refused(op, **kw):
        try:
            call(op, **kw)
        except RuntimeError:
            return
        raise AssertionError("unexpected access to " + op)
    try:
        request(endpoint, secrets.token_hex(32), "online_players")
        raise AssertionError("stranger reached manager")
    except RuntimeError:
        pass
    refused("sql_query")
    refused("query_rows", table="gm_tokens")
    refused("delete_row", table="characters")
    refused("quest_delete", quest=1)
    refused("teleport_character", character="Nobody", world=6, x=1, y=1, z=1)
    assert not call("online_players")["players"]
    assert call("broadcast", text="Current test profile")["sentTo"] == 0
    print("Owner-only access, allowlist and account safety passed")
    tables = {}
    for t in ("accountinfo", "characters", "npcs", "npcrespawn", "loottables", "npcloot", "itempattern", "spellpattern"):
        data = call("query_rows", table=t)
        print(t, data["total"], list(data['rows'][0]) if data["total"] else "")
        tables[t] = data["rows"]
    listed = call("quest_list", limit=10)
    assert listed["quests"]
    q = call("quest_get", quest=listed["quests"][0]["questid"])
    print("Quest catalog", listed["total"], "quests")
    assert "revision" in q
    snap = call("backup", label="manual")
    assert (home / snap["path"]).stat().st_size == snap["bytes"] > 0
    print("Consistent backup",snap)
    if not full:
        return
    made = call("create_account", username="Fixture01", password=secrets.token_hex(8))
    aid = made["accountid"]
    for val in (True,False):
        call("ban_account", account=aid, banned=val, reason="Profile test")
        status=call("query_rows", table="accountinfo", search="Fixture01")["rows"][0]
        assert status["acctstatus"] == (-1 if val else 1) and "pwhash" not in status
    print("Account moderation passed")
    for table,field in [("loottables","weight"),("npcs","npc_level")]:
        row=dict(tables[table][0])
        key=row.pop("__key")
        fresh=call("update_row",table=table,key=key,expect=row,values={field:2 if row[field]!=2 else 3})
        print(table,fresh.get("live"))
        refused("update_row",table=table,key=key,expect=row,values={field:3})
    created = call("quest_save",quest=dict(name="Harbor trial", enabled=0), steps=[dict(kind="talk",target="Guide",journal="Find Guide")],unlocks=[])
    q=call("quest_get",quest=created["questid"])
    args={k:q[k] for k in ("quest","steps","unlocks","revision")}
    args["steps"][0]["journal"]="Visit the old harbor"
    revised=call("quest_save",**args)
    assert revised["live"].startswith(("New offers use this revision","at once")),revised
    assert call("quest_get",quest=created["questid"])["steps"][0]["journal"]=="Visit the old harbor"
    refused("quest_save",**args)
    print("Atomic quest save, reload and stale edit rejection passed")
    assert call("audit_log")["total"]>=6
    print("Activity log passed")
    widgets(endpoint,token)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload",type=Path,help="Directory with gameserver.exe and session.exe")
    parser.add_argument("seed",type=Path,help="Clean community starter database")
    parser.add_argument("--full",action="store_true")
    opts=parser.parse_args()
    token=secrets.token_hex(32)
    with tempfile.TemporaryDirectory(prefix="EQX-owner-") as tmp:
        home=Path(tmp)
        cfg=Path(__file__).resolve().parent.parent/"server"
        (home/"config.yaml").write_text((cfg/"config.yaml").read_text().replace("10070","30070").replace("9735","29735"))
        (home/"host.ini").write_text("name = Fixture\nbind = 127.0.0.1\nport = 30744\nplayers = 4\nlan_discovery = false\n")
        shutil.copyfile(opts.seed,home/"initial.db")
        p=subprocess.Popen([opts.payload.resolve()/"gameserver.exe"],cwd=home,stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,EQOAX_ISOLATED="1",
            EQOAX_MANAGED="1",EQOAX_OWNER_TOKEN=token), text=True,encoding="utf-8",errors="replace")
        lines=queue.Queue()
        def watch():
            with p.stdout:
                for line in p.stdout: lines.put(line.rstrip())
            lines.put(None)
        threading.Thread(target=watch,daemon=True).start()
        endpoint=None
        startup=[]
        try:
            deadline=time.monotonic()+90
            while time.monotonic()<deadline:
                line=lines.get(timeout=90)
                if line is None:
                    raise RuntimeError("\n".join(startup[-12:]))
                startup.append(line)
                if line.startswith("EQOAX_MANAGER "):
                    endpoint=line.split()[-1]
                    break
            assert endpoint
            check(endpoint,token,home,opts.full)
        finally:
            if p.poll() is None:
                p.stdin.write("stop\n")
                p.stdin.close()
            p.wait(timeout=90)
            while not lines.empty():
                line=lines.get()
                if line:startup.append(line)
            if p.returncode or "Server stopped" not in "\n".join(startup):
                raise RuntimeError("\n".join(startup[-12:]))
            print("Shutdown saved and stopped")


if __name__=="__main__":
    main()
