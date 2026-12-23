# SPDX-License-Identifier: AGPL-3.0-or-later
"""Private profile storage. Never copy binaries or follow links from an imported host."""
from __future__ import annotations
import contextlib
import datetime
import gzip
import hashlib
import ipaddress
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import stat
import subprocess
import tempfile
import urllib.request
import uuid
import zipfile

import yaml
from game_rules import apply_rules, read_rules, MAP_FLAGS

DB_FILE = 'eqoa-open-20261219.db.gz'
DB_URL = 'https://github.com/DabDavis/eqoa-server/releases/download/open-db-20261219/' + DB_FILE
DB_PACKED = '8dcdc2a16274054e8afa199f9922fd3ee75e973084357244ad2724f939d5541b'
DB_HASH = '4f626e8b8b0637aba4e7966e922a95ff36b0e666f0a878108ce3a67ed4d957b1'
STARTERS = {
    DB_PACKED: DB_HASH,
    'dfb74024e0d84771cfbbe06db80c16d1ed9fa0a89c535cd5023ac7bc1217461e':
        'de2a87cd14173965e058dde96b48fd86c27a7feeb7da245f5a6993e429aef0b5',
}
DISC_HASH = '87a3924901f18ff9cdef6846177d35292e73377e88b05a9b7a872272c5192d2b'
WORLD_FILES = ['worlds/models.txt','worlds/swings.txt'] + [
    f'worlds/ground/{i}.{ext}' for i in range(6) for ext in ('env','profiles','walls','ground')]
SAVE = ['save/world.db', 'save/world.db-wal', 'save/world.db-journal','save/server-identity.bin']
CONFIG = ['host.ini','config.yaml']
EXTRA = ['manager-audit.jsonl']
COMPOSED = {
    i: [f'worlds/world{i}.ESF', f'worlds/world{i}.json'] + [
        f'worlds/ground/{i}.{ext}' for ext in ('env','profiles','walls','ground')]
    for i in range(10,22)
}
ALLOWED = set(SAVE + WORLD_FILES + CONFIG + EXTRA).union(*COMPOSED.values())
FLAGS = getattr(subprocess,'CREATE_NO_WINDOW',0)


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def linked(p):
    return p.is_symlink() or bool(getattr(p.lstat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def check_child(folder, name):
    p = folder
    for part in name.split('/'):
        p = p / part
        if p.exists():
            require(not linked(p), f'Unexpected link in {name}')
    return p


def atomic(path, raw):
    tmp = path.with_name('.write-' + uuid.uuid4().hex)
    try:
        with tmp.open('xb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def read_text(p):
    require(p.stat().st_size < 2**20, 'Configuration exceeds 1 MiB.')
    return p.read_text(encoding='utf-8-sig')


def valid_name(name):
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _-]{0,39}', name) and
            not re.fullmatch(r'(?i:con|prn|nul|aux|(?:com|lpt)\d)', name) and name==name.strip(),
            'Use 1–40 letters, numbers, spaces, underscores or dashes. Begin with a letter or number.')
    return name


def positive(v, name, lo, hi):
    require(str(v).isdecimal() and lo <= int(v) <= hi, f'{name} must be between {lo} and {hi}.')
    return int(v)


def load_settings(folder):
    ini = {}
    for line in read_text(folder/'host.ini').splitlines():
        if line.strip() and not line.lstrip().startswith('#'):
            key, val = line.split('=', 1)
            ini[key.strip()] = val.strip()
    gateway = {k: ini.get(k,'') for k in ['name','welcome','bind','port','players','share_address']}
    gateway['lan_discovery'] = ini.get('lan_discovery','true') == 'true'
    # Older profiles have no hold shortcut. Preserve their tap behavior.
    for key in MAP_FLAGS:
        raw = ini.get(key, 'false' if key=='map_shortcut' else 'true')
        require(raw in ('true','false'), f'Use true or false for {key}.')
        gateway[key] = raw=='true'
    config = yaml.safe_load(read_text(folder/'config.yaml'))
    gateway['allow_auto_register'] = bool(config['auth'].get('allow_auto_register',False))
    gateway.update(read_rules(config))
    return gateway


def bank_mode_locked(folder):
    """A bank mode change needs a migration once a world has character data.

    A shared account's tunar lives in accountbank, not characters.bankTunar.
    Deleted characters can leave bank items and shared balances behind.
    """
    try:
        p = check_child(folder, 'save/world.db')
        if not p.exists():
            return False
        uri = p.resolve().as_uri() + '?mode=ro'
        with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=0.2)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('PRAGMA query_only=ON')
            tables = {row[0].lower() for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if 'characters' not in tables:
                return True
            return any(db.execute(f'SELECT 1 FROM {name} LIMIT 1').fetchone()
                       for name in ('characters', 'charinventory', 'accountbank', 'accountbank_holders')
                       if name in tables)
    except (OSError, ValueError, sqlite3.Error):
        return True


def encode_settings(folder, settings, isolated=True, *, template=None):
    values = dict(settings)
    for key, limit in [('name',47),('welcome',127),('share_address',101)]:
        val = values[key].strip()
        require(len(val)<=limit and (val or key!='name') and val.isascii() and
                all(32<=ord(c)<=126 and c!='|' for c in val),
                f'{key} accepts up to {limit} printable ASCII characters without a vertical bar.')
        values[key] = val
    ipaddress.IPv4Address(values['bind'])
    values['port'] = positive(values['port'],'Xbox port',1,65535)
    values['players'] = positive(values['players'],'Players',1,256)
    require(values['port'] not in (9735,29735), 'Select a different Xbox port from the private login port.')
    if values['share_address']:
        host, colon, port = values['share_address'].partition(':')
        require(len(host)<96 and all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', s)
               for s in host.split('.')), 'Enter a host name or IPv4 address with an optional port.')
        if colon:
            positive(port, 'Invite port', 1, 65535)
    for key in MAP_FLAGS:
        if key not in values:
            values[key]=load_settings(folder)[key]
        require(type(values[key]) is bool, f'Use on or off for {key}.')
    ini = ''.join(f'{key} = {str(values[key]).lower() if isinstance(values[key],bool) else values[key]}\n'
                  for key in ('name','welcome','bind','port','players','lan_discovery','share_address',*MAP_FLAGS))
    original = yaml.safe_load(read_text(folder/'config.yaml'))
    cfg = original if template is None else yaml.safe_load(read_text(template))
    # A restored or duplicated world's existing mode must survive the switch
    # to a fresh template. Compare with the source profile, never the template.
    if 'account_bank' in values and values['account_bank'] != read_rules(original)['account_bank']:
        require(not bank_mode_locked(folder),
                'This world has character or bank data. Choose a bank type in an empty profile.')
    # The local manager controls these paths and internal ports, including for migrated worlds.
    cfg['server'].update(bind_address='127.0.0.1',server_ip='127.0.0.1',auth_port=29735 if isolated else 9735,
        game_port=30070 if isolated else 10070, account_port=0,patch_port=0,db_path='save/world.db')
    cfg['auth'].update(bind_address='127.0.0.1',allow_auto_register=bool(values['allow_auto_register']))
    cfg['patch'].update(worlds_dir='worlds',worlds_udp_port=0)
    cfg['gm'].update(port=0, bind='127.0.0.1')
    apply_rules(cfg, values, original=original)
    return { 'host.ini':ini.encode(), 'config.yaml':yaml.safe_dump(cfg, sort_keys=False).encode() }


def configure(profile, settings, isolated=True, *, template=None):
    files = encode_settings(profile,settings,isolated,template=template)
    prev = {n:(profile/n).read_bytes() for n in files}
    try:
        for n, data in files.items():
            atomic(profile/n, data)
    except Exception:
        for n, data in prev.items():
            atomic(profile/n, data)
        raise


def free_ports(settings, isolated=True):
    for host,port,typ in [(settings['bind'],int(settings['port']),socket.SOCK_STREAM),
            ('127.0.0.1',29735 if isolated else 9735,socket.SOCK_STREAM),
            ('127.0.0.1',30070 if isolated else 10070,socket.SOCK_DGRAM)]:
        with socket.socket(socket.AF_INET,typ) as s:
            try:
                if os.name=='nt':
                    s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
                s.bind((host,port))
            except OSError as e:
                raise ValueError(f'Unable to open {host}:{port}. Check the address or stop the other host first.') from e


@contextlib.contextmanager
def stopped(folder):
    """Use the same first-byte lock as the Xbox world. Refuse hot folder copies."""
    lock = check_child(folder, 'save/world.lock')
    if not (folder/'save').exists():
        yield
        return
    with lock.open('rb' if lock.exists() else 'a+b') as f:
        f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as e:
            raise ValueError('This world is in use. Stop it before continuing.') from e
        yield


def validate_copy(p):
    # Open the *copy* normally so any committed WAL is included.
    require(p.is_file() and p.stat().st_size>0, 'Missing saved world database.')
    with contextlib.closing(sqlite3.connect(p.resolve().as_uri()+'?mode=rw',uri=True)) as db:
        db.execute('pragma trusted_schema=off')
        require(db.execute('pragma quick_check').fetchall()==[('ok',)], 'Database check failed.')
        for table in ('quests','characters','accountinfo','npcs'):
            db.execute(f'SELECT 1 FROM {table} LIMIT 1')
        db.execute('pragma wal_checkpoint(truncate)')


def terrain_summary(folder):
    """Read ground headers on profile changes, outside the UI polling loop."""
    worlds = folder/'worlds'
    if not worlds.is_dir():
        return 'Community, no terrain', 'NPCs can float or sink on hills. To add terrain, stop the server and use Import ISO in Profiles & backups.'
    try:
        extra = [i for i in COMPOSED if (worlds/f'world{i}.json').is_file()]
        for i in [*range(6), *extra]:
            with (worlds/'ground'/f'{i}.ground').open('rb') as f:
                if f.read(8) != b'EQGR\x01\0\0\0':
                    raise ValueError
    except (OSError, ValueError):
        return 'Incomplete terrain', 'A terrain file is missing or unreadable. Stop the server and repeat Import ISO in Profiles & backups.'
    return ('Disc + community worlds' if extra else 'Disc, 6 regions'), ''


def check_worlds(folder):
    names=list(WORLD_FILES)
    for group in COMPOSED.values():
        if any(check_child(folder,key).exists() for key in group):
            names.extend(group)
    for name in names:
        p = check_child(folder,name)
        require(p.is_file() and p.stat().st_size>0, f'Incomplete disc import. Missing {name}.')


def validate_identity(p):
    require(p.is_file() and 8<=p.stat().st_size<=32768, 'Missing or invalid Xbox server identity.')
    raw=p.read_bytes()
    keylen=int.from_bytes(raw[:4],'little')
    require(0<keylen<=len(raw)-5 and raw[4]==48 and raw[4+keylen]==48,
            'Invalid Xbox server identity. Please use an intact backup.')


class Profiles:
    def __init__(self, home, payload, isolated=True):
        self.home, self.payload, self.isolated = Path(home), Path(payload), isolated
        self.root=self.home/'profiles'
        self.root.mkdir(exist_ok=True, parents=True)
        self.seed=self.home/'starter.db'

    def names(self):
        return sorted((p.name for p in self.root.iterdir() if p.is_dir() and not linked(p)
                 and (p/'host.ini').is_file() and not p.name.startswith('.')), key=str.casefold)

    def get(self, name):
        path=self.root/valid_name(name)
        require(path.is_dir() and not linked(path),'Select an existing profile.')
        return path

    def ready(self):
        return self.seed.is_file() and sha(self.seed) in STARTERS.values()

    def fetch(self, source=None):
        with tempfile.TemporaryDirectory(dir=self.home) as scratch:
            base=Path(scratch)
            downloading=source is None
            if downloading:
                source=base/'download.gz'
                with urllib.request.urlopen(DB_URL,timeout=30) as r, source.open('xb') as dst:
                    require(r.geturl().startswith('https://'), 'Unexpected download location.')
                    while chunk:=r.read(1<<18):
                        require(dst.tell()+len(chunk)<=10_000_000,'Unexpected starter download size.')
                        dst.write(chunk)
            src=Path(source)
            p=base/'starter.db'
            require(src.stat().st_size<=46_000_000,'Unexpected database size.')
            digest=sha(src)
            if downloading:
                require(digest == DB_PACKED, 'Unexpected starter download. Your current worlds are unchanged.')
            if digest in STARTERS:
                with gzip.open(src,'rb') as z, p.open('xb') as dest:
                    shutil.copyfileobj(z,dest)
            elif digest in STARTERS.values():
                shutil.copyfile(src,p)
            else:
                raise ValueError(f'Starter checksum mismatch. Select {DB_FILE} or the matching uncompressed database.')
            require(sha(p)==STARTERS.get(digest,digest), 'Starter database failed verification.')
            p.replace(self.seed)

    def _read_zip(self, archive, dst):
        with zipfile.ZipFile(archive) as z:
            seen=set()
            total=0
            for f in z.infolist():
                key=f.filename
                require(key in ALLOWED and key not in seen and not stat.S_ISLNK(f.external_attr>>16),
                        'Only a server backup ZIP can be restored.')
                seen.add(key)
                total+=f.file_size
                require(total<64*1024**3 and f.file_size<shutil.disk_usage(self.home).free, 'Insufficient restore space.')
                out=dst/key
                out.parent.mkdir(parents=True,exist_ok=True)
                with z.open(f) as src, out.open('xb') as target:
                    shutil.copyfileobj(src,target,1<<20)

    def create(self, name, source=None, duplicate=False, snapshot=None):
        dst=self.root/valid_name(name)
        require(not dst.exists(),'Choose an unused profile name.')
        with tempfile.TemporaryDirectory(dir=self.home) as scratch:
            tmp=Path(scratch)/'profile'
            tmp.mkdir()
            if source:
                src=Path(source)
                if src.is_dir():
                    require(not linked(src),'Use the original profile directory.')
                    with stopped(src):
                        for key in ALLOWED:
                            f=check_child(src,key)
                            if f.is_file():
                                (tmp/key).parent.mkdir(exist_ok=True,parents=True)
                                shutil.copyfile(f,tmp/key)
                else:
                    self._read_zip(src,tmp)
                if snapshot:
                    snap=Path(snapshot).resolve()
                    require(duplicate and src.is_dir() and snap.parent == (src/'backups').resolve()
                            and snap.suffix=='.db' and snap.is_file() and not linked(snap),
                            'Choose a snapshot from the selected profile’s backups directory.')
                    for rel in SAVE[:3]:
                        (tmp/rel).unlink(missing_ok=True)
                    shutil.copyfile(snap,tmp/'save/world.db')
                validate_copy(tmp/'save/world.db')
                if duplicate:
                    # Always generate a new identity for a cloned test server.
                    (tmp/'save/server-identity.bin').unlink(missing_ok=True)
                else:
                    validate_identity(tmp/'save/server-identity.bin')
                if (tmp/'worlds').exists():
                    check_worlds(tmp)
            for key in CONFIG:
                if not (tmp/key).exists():
                    shutil.copyfile(self.payload/key,tmp/key)
            values=load_settings(tmp)
            # Import only fields visible in the manager. Never inherit arbitrary
            # services, log paths, mail settings or remote control endpoints.
            if duplicate or not source:
                values['name']=name
            if duplicate:
                values.update(bind='127.0.0.1',lan_discovery=False,share_address='')
            configure(tmp,values,self.isolated,template=self.payload/'config.yaml')
            tmp.rename(dst)
        return dst

    def prepare(self, p):
        for key in ALLOWED:
            check_child(p,key)
        with stopped(p):
            values=load_settings(p)
            free_ports(values,self.isolated)
            configure(p,values,self.isolated)
            if (p/'worlds').exists():
                check_worlds(p)
            save=p/'save/world.db'
            if not save.exists():
                require(not (p/'save/server-identity.bin').exists(), 'Missing world database. Restore a backup.')
                require(self.ready(),'Get the verified starter database before creating a world.')
                shutil.copyfile(self.seed,p/'initial.db')
            else:
                require(save.stat().st_size>0, 'Saved database is empty. Restore a backup.')
        return values

    def backup(self, p, live_db=None):
        target=self.home/'backups'/p.name
        target.mkdir(parents=True,exist_ok=True)
        out=target/(datetime.datetime.now().strftime('%Y-%m-%d_%H%M%S_%f')+'.zip')
        with tempfile.TemporaryDirectory(dir=target) as tmp:
            path=Path(tmp)/'snapshot.zip'
            lock=stopped(p) if not live_db else contextlib.nullcontext()
            with lock, zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
                for key in sorted(ALLOWED):
                    if live_db and key in SAVE[1:3]:
                        continue
                    f=live_db if key==SAVE[0] and live_db else check_child(p,key)
                    if f.is_file():
                        z.write(f,key)
                require({SAVE[0], SAVE[3]} <= set(z.namelist()),'Start the profile once before backing it up.')
            with zipfile.ZipFile(path) as z:
                require(not z.testzip(),'Backup check failed.')
                verify=Path(tmp)/'check'
                for rel in SAVE:
                    if rel in z.namelist():
                        z.extract(rel,verify)
                validate_copy(verify/SAVE[0])
                validate_identity(verify/SAVE[3])
            path.rename(out)
        return out

    def import_disc(self, p, image, log):
        with stopped(p):
            image=Path(image).resolve()
            log('Checking the Frontiers disc image…')
            require(image.stat().st_size==3056369664 and sha(image)==DISC_HASH,
                    'Expected North American Frontiers, SLUS_207.44 version 1.02.')
            with tempfile.TemporaryDirectory(dir=p) as scratch:
                target=Path(scratch)/'worlds'
                target.mkdir()
                for tool,flag,out in [('modelbake','-out','models.txt'),('modelbake','-swings','swings.txt'),
                                      ('groundbake','-out','ground')]:
                    log('Importing '+out+'…')
                    proc=subprocess.run([self.payload/(tool+'.exe'),'-iso',image,flag,target/out],
                        cwd=scratch,creationflags=FLAGS,capture_output=True,env=dict(os.environ,GOMEMLIMIT='3GiB'))
                    require(proc.returncode==0, 'Import failed. '+proc.stderr[-350:].decode(errors='replace'))
                import sys
                if not getattr(sys,'frozen',False):
                    module_dir=str(Path(__file__).resolve().parents[1])
                    if module_dir not in sys.path:sys.path.insert(0,module_dir)
                import extra_worlds
                extra_worlds.compose(self.payload,image,target,log,bake=True)
                check_worlds(Path(scratch))
                previous=p/'worlds'
                old=p/('worlds-before-'+uuid.uuid4().hex[:10])
                if previous.exists():
                    previous.rename(old)
                try:
                    target.rename(previous)
                except Exception:
                    if old.exists():
                        old.rename(previous)
                    raise
                log('Imported six original worlds and twelve community worlds.')
