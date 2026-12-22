# SPDX-License-Identifier: AGPL-3.0-or-later
"""Own exactly one world process and its managed Xbox listener."""
import collections
import os
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time

import gm
from profiles import FLAGS, require


class World:
    def __init__(self, store, profile, log):
        self.store, self.profile, self.log = store, profile, log
        self.endpoint = self.token = ''
        self.addresses = []
        self.fingerprint = []
        self.online = 0
        self.ready = threading.Event()
        self.ended = threading.Event()
        self.stopping = False
        self.saved = False
        self.p = None
        self.last = collections.deque(maxlen=5)

    def start(self):
        self.settings=self.store.prepare(self.profile)
        self.token=secrets.token_hex(32)
        env=dict(os.environ, EQOAX_MANAGED='1', EQOAX_OWNER_TOKEN=self.token,
                 EQOAX_ISOLATED='1' if self.store.isolated else '0')
        self.p=subprocess.Popen([str(self.store.payload/'gameserver.exe')], cwd=self.profile, env=env,
            creationflags=FLAGS, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, errors='replace', encoding='utf8',bufsize=1)
        threading.Thread(target=self._watch,daemon=True).start()
        until=time.monotonic()+120
        while not self.ready.wait(.1):
            if self.ended.is_set():
                raise RuntimeError('Server could not start.\n'+'\n'.join(self.last)[-650:])
            if time.monotonic()>until:
                self.stop()
                raise RuntimeError('The Xbox listener did not start within two minutes.')
        require(self.alive(), 'The world stopped during startup. See Live log.')
        return self

    def _watch(self):
        fp=0
        listening=False
        try:
            for raw in self.p.stdout:
                line=raw.strip()
                if not line:
                    continue
                hit=re.fullmatch(r'EQOAX_MANAGER (http://127\.0\.0\.1:\d+)',line)
                if hit:
                    self.endpoint=hit.group(1)
                else:
                    if line.startswith('Local address: '):
                        self.addresses.append(line.split()[-1])
                    if line=='Xbox server fingerprint':
                        fp=2
                    elif fp and re.fullmatch('[A-F0-9]{32}',line):
                        self.fingerprint.append(line)
                        fp-=1
                    if ' listening on ' in line and ' for up to ' in line:
                        listening=True
                    if m:=re.fullmatch(r'Player (?:joined|left)\. (\d+) online\.',line):
                        self.online=int(m[1])
                    if line.endswith('Server stopped'):
                        self.saved=True
                    if 'Use Ctrl+C' not in line:
                        clean=line.replace(self.token,'[private]')
                        self.last.append(clean)
                        self.log(clean)
                if listening and self.endpoint and len(self.fingerprint)==2:
                    self.ready.set()
        finally:
            self.p.wait()
            self.p.stdout.close()
            self.p.stdin.close()
            self.ended.set()

    def alive(self):
        return self.p is not None and self.p.poll() is None

    def command(self, name, **args):
        require(self.alive() and self.ready.is_set(), 'Start the server first.')
        return gm.request(self.endpoint,self.token,name,args)

    def backup(self):
        path=self.command('backup',label='manual')['path']
        snap=(self.profile/path).resolve()
        require(snap.is_relative_to((self.profile/'backups').resolve()) and snap.is_file(),
                'Snapshot not found.')
        return self.store.backup(self.profile,snap)

    def stop(self, grace=0):
        if not self.alive():
            return
        self.stopping=True
        if self.online and grace and self.ready.is_set():
            try:
                self.command('broadcast',text=f'Server stopping in {grace} seconds. Please camp now.')
            except Exception as exc:
                self.log(f'Could not send the warning. {exc}')
            until=time.monotonic()+grace
            while self.online and self.alive() and time.monotonic()<until:
                time.sleep(.25)
        # The owner pipe closes automatically if the app exits unexpectedly.
        # This path waits for the same server-side save sequence as Ctrl+C.
        if self.alive():
            try:
                self.p.stdin.write('stop\n')
                self.p.stdin.flush()
            except (BrokenPipeError,ValueError,OSError):
                pass
        require(self.ended.wait(90),'Still waiting for shutdown. Leave the manager open and check the log.')
        require(self.p.returncode==0 and self.saved,'Shutdown could not be confirmed. Check the log and backup.')
        self.token=''
