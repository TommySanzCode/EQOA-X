"""Use a frozen client for a comparison without changing the active source tree."""
import hashlib
import json
import shutil
from pathlib import Path

HERE=Path(__file__).resolve().parent
FROZEN=HERE/'runs/boot-focus/fix06/records'
XBOX=HERE.parent
BASE='d72694d54e034a98b86337c1612f36168cae070930beed0b9f41140c1b88419b'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def checked_06():
    return checked('06',BASE,84)

def checked_06a():
    return checked('06a','2f122482df6814bc5fb96921ae50e77ccc0f4755eed6d4f5d7b0609df34451e0',87)

def checked_06b():
    return checked('06b','6c732c209f2634cfcdd80ed869cc7df98abe78d4147483320ce22c62a614545b',87)

def checked_06c():
    return checked('06c','d59c530c73ef8eea6cd7cfdbfca5f5294f87816d601d70f3f35e7f64f5bf4e09',90)

def checked_06d():
    return checked('06d','98b0e95e877b5135d81c975bf078fc46d57b4146bc0c937cc89275fb411b4d22',90)

def checked_06e():
    return checked('06e','f803fb13bedf0f94ea41955c892b866e9c1dfd0c0178df0ed2d2481f469a2169',90)

def checked_06f():
    return checked('06f','44f50dc71761eaed27906f5bac2c90fdd3411bcc80e7a5c6753f4c4fd06b1863',91)

def checked_06g():
    return checked('06g','3c8548b6e7b25bd867968c1c28d77879958b4dddaa0e5bc59397ff7e00cbc54a',93)

def checked(label,xbe,count):
    record=HERE / 'runs/boot-focus' / ('fix'+label) / 'records'
    receipt=json.loads((record/'client.json').read_text())
    if receipt['client_sha256']!=xbe or sha(XBOX/'dist/playtests'/('Build-'+label)/'EQOA/client.xbe')!=xbe:
        raise ValueError('Wrong client for '+label)
    files={Path(name).name:h for name,h in receipt['sources'].items() if name.startswith('xbox/src/')}
    src=record/'reviewed'
    if len(files)!=count or set(files)!={p.name for p in src.iterdir()}:
        raise ValueError('Incomplete source archive')
    for name,digest in files.items():
        if sha(src/name)!=digest:
            raise ValueError('Changed source '+name)
    return src

def restore_experiment(work,version):
    """Reproduce the source baseline of world111..117 in an isolated nxdk build."""
    dst=work.resolve(strict=True)
    if dst.parent!=XBOX or not dst.name.startswith('obj-'):
        raise ValueError('Expected disposable build tree')
    lab=HERE/'runs/boot-focus'
    stream=lab/'stream110-source'
    copy=lab/'move113-source'
    known={110:(stream,'85a2bb534a44f5e7d598e348ab0d3131ef3b2f38d8ace988281cecabda5222da'),
           113:(copy,'8829f2aaef40fe7bb1d8bf3961ba7b515fd8493b926be95eccbcadfb6c0dc471')}
    selected,expected=known[version]
    receipt=selected/'receipt.json'
    if sha(receipt)!=expected:raise ValueError('Review renderer inputs')
    baseline=checked_06b()
    files=json.loads(receipt.read_text())
    if set(files)!={p.name for p in baseline.iterdir()}|{'mesh_stream.hpp'}:
        raise ValueError('Incomplete source archive')
    for name,digest in files.items():
        source=next(p/name for p in (selected,stream,baseline) if (p/name).is_file())
        if sha(source)!=digest:raise ValueError('Stale renderer '+name)
        shutil.copyfile(source,dst/name)
    # No extra headers added to later clients are included by the above files.

def restore_06(work):
    """Only substitute into an empty, temporary test source folder."""
    runs=(HERE/'runs').resolve()
    work=work.resolve(strict=True)
    if not work.is_relative_to(runs) or work==runs or any(work.iterdir()):
        raise ValueError('Expected a new folder under validation/runs')
    for item in checked_06().iterdir():
        shutil.copyfile(item,work/item.name)
