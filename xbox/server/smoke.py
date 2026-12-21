"""A disposable, loopback-only PC server test for the Xbox port. No accounts."""
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import tempfile
import time

from prepare import DB_SHA, LOCAL, SERVER, digest, require

HOST = "127.0.0.1"


def unused(kind):
    with socket.socket(socket.AF_INET, kind) as s:
        s.bind((HOST,0))
        return s.getsockname()[1]


def config(udp, http, note):
    return f"""server:
  game_port: {udp}
  patch_port: {http}
  auth_port: 0
  account_port: 0
  bind_address: "{HOST}"
  server_ip: "{HOST}"
  db_path: "world.db"
auth:
  bind_address: "{HOST}"
  allow_auto_register: false
  require_tcp_login: true
patch:
  worlds_udp_port: 0
  news: "{note}"
gm:
  port: 0
  bind: "{HOST}"
"""


def stop(proc):
    if proc.poll() is not None:
        return "already exited"
    try:
        proc.send_signal(signal.CTRL_BREAK_EVENT if os.name=="nt" else signal.SIGINT)
        proc.wait(timeout=8)
        return "signal"
    except (OSError,subprocess.TimeoutExpired):
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=8)
        return "terminated private process"


def poll(proc, log, udp, http, note):
    until = time.monotonic()+90
    while time.monotonic()<until:
        lines = log.read_text(encoding="utf8",errors="replace")
        if proc.poll() is not None:
            raise RuntimeError("PC server exited early\n"+lines[-1400:])
        if f"Game server ready on port {udp}" in lines:
            require(f"UDP listener started on {HOST}:{udp}" in lines,"Unexpected UDP binding")
            require(f"Patch server ready on port {http}" in lines,"No patch service")
            for off in ("Auth server ready","Account registration server ready"):
                require(off not in lines,"Unexpected service")
            conn = HTTPConnection(HOST, http, timeout=4)
            try:
                conn.request("GET","/patch/web/eqoa/motd/news.html")
                response = conn.getresponse()
                require(response.status==200 and response.read(256)==note.encode("ascii"),
                        "Wrong server response")
            finally:
                conn.close()
            return
        time.sleep(.2)
    raise TimeoutError("No server ready signal in 90 seconds")


def run():
    db,exe = LOCAL/"eqoa.db", LOCAL/"gameserver.exe"
    require(exe.is_file(),"Build the local server first")
    require(digest(db)==DB_SHA,"Use the pristine snapshot")
    report = dict(revision=SERVER,server_sha256=digest(exe),database_sha256=DB_SHA)
    with tempfile.TemporaryDirectory(dir=LOCAL) as tmp:
        home = Path(tmp)
        shutil.copyfile(db,home/"world.db")
        udp,http = unused(socket.SOCK_DGRAM),unused(socket.SOCK_STREAM)
        note = "Private PC smoke "+secrets.token_hex(8)
        settings = home/"config.yaml"
        settings.write_text(config(udp,http,note),encoding="ascii")
        log = home/"probe.log"
        flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name=="nt" else 0
        env = {k:v for k,v in os.environ.items()
               if k.upper() in ("PATH","SYSTEMROOT","WINDIR","TEMP","TMP","COMSPEC")}
        with log.open("xb") as writer:
            proc = subprocess.Popen([exe,"-config",settings],cwd=home,env=env,
                                    stdin=subprocess.DEVNULL,stdout=writer,stderr=subprocess.STDOUT,
                                    creationflags=flags)
            try:
                poll(proc,log,udp,http,note)
            finally:
                report["stop"] = stop(proc)
                report["exit_code"] = proc.returncode
        for kind,port in ((socket.SOCK_STREAM,http),(socket.SOCK_DGRAM,udp)):
            with socket.socket(socket.AF_INET,kind) as s:
                if kind==socket.SOCK_STREAM:
                    s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                s.bind((HOST,port))
        report.update(host=HOST,udp_listener=True,http_news=200,accounts=False)
    require(digest(db)==DB_SHA,"Original database changed")
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    run()
