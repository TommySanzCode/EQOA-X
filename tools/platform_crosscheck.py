"""Cross-check standalone login XML and the second EE card wrapper on the supplied disc."""
from contextlib import closing
from hashlib import sha256
import argparse
import json
from pathlib import Path
import sqlite3
import struct
import sys
import xml.etree.ElementTree as ET

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.platform_evidence import DISC, OUT, check, segments, word
from tools.ui_gap import UIEvidence, STATION
from tools.frame_ee import FrameEE
from containers import unpack_pak

XML_HASH = '2901fcde302cce1a317a7d9a282d30f69d4393e3f04d322968fbbc3b3286c5df'
NT_HASH = 'c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
IMAGE, OWNER, CONTEXT, UI = 0x14000,0x12000,0x10000,0x1afe0
DICT, NODES, RASTER = 0x15000,0x20000,0x16000
SUPPORT = (0x8c1410,0x8c12c0,0x8095c8,0x809528,0x808538,0x8bf038,
           0x800618,0x800810,0x8011b0,0x8c0408,0x8c0660,0x8c4b48,
           0x8c1618,0x8c1728,0x8c1958,0x8c1c18,0x809668,0x8c7cb8)
WRAPPER, REQUEST, RESPONSE = 0x17a860,0x10e4840,0x10e5d80


def pages(e):
    raw = (DISC/'DATA/LOGIN.XML').read_bytes()
    check(sha256(raw).hexdigest()==XML_HASH, 'standalone login revision')
    (packed,) = (data for name,_,data in unpack_pak((DISC/'STATION.PAK').read_bytes())
                 if name.lower()=='data/ui/login.xml')
    check(packed==(OUT.parent/'assets/station/data/ui/login.xml').read_bytes(), 'packed login')
    literal = e.literal(0xc9fe28)
    check(literal=='data/ui/login.xml', 'login literal')
    for site in (0xc136a4,0xc15400):
        check(e.read(site-8)==0x3c0500ca and e.read(site)==0xc000000|(0xc14a50>>2)
              and e.read(site+4)==0x24a5fe28, 'Station login load site')
    page = ET.fromstring(raw)
    (title,) = (el for el in page.iter('Text') if el.find("Image[@imageType='LoginPlaqueTile']") is not None)
    img = title.find('Image')
    check(img.get('tile')=='horiz' and img.get('capTexture')=='LoginPlaqueLeft','cap and tiling')
    check(not ET.fromstring(packed).findall(".//Image[@imageType='LoginPlaqueTile']"),'packed tile')
    return dict(standalone_sha256=XML_HASH,standalone_size=len(raw),packed_sha256=sha256(packed).hexdigest(),
                packed_size=len(packed),station_literal=literal,
                tile_offset=raw.index(b'LoginPlaqueTile'),title=title.get('val'),
                alignment=title.get('alignment'),image=img.attrib,
                xy=[int(title.find('Position').get(k)) for k in ('x','y')],
                wh=[int(title.find('Size').get(k)) for k in ('width','height')])


def mount_dictionary(m):
    with closing(sqlite3.connect((OUT.parent/'assets/frontiers.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        keys = [row[0] for row in db.execute(
            'select distinct resource_id from header_key where kind=4096 order by resource_id')]
    def branch(lo,hi):
        if lo>=hi:
            return 0
        mid = (lo+hi)//2
        node = mid+1
        struct.pack_into('<5I',m.mem,NODES+28*node+8,branch(lo,mid),branch(mid+1,hi),keys[mid],1,node)
        return node
    m.store(DICT+8,NODES)
    m.store(DICT+12,branch(0,len(keys)))
    return keys


def draw(e, page):
    """Supply a Station image object from standalone XML fields, without assuming activation."""
    m = FrameEE(e)
    m.words = {pc:e.read(pc) for a in SUPPORT for pc in e.body(a)}
    station = e.loads[STATION]
    m.mem.extend(bytes(STATION-len(m.mem))+station)
    m.code.append(range(STATION, STATION+len(station)))
    for lo,hi in ((0xc0db90,0xc0e020),(0xc0a9d0,0xc0af60),(0xc0e418,0xc0e5cc)):
        m.words.update((pc,e.read(pc)) for pc in range(lo,hi,4))
    def strcmp(r):
        s = bytes(m.mem[r[4]:m.mem.index(0,r[4])]).decode('ascii')
        t = e.literal(r[5])
        if e.read(r[31]-8)==0x0c04cb94:
            s,t = s.lower(),t.lower()
        r[2] = int(s!=t)
    # Enter the linked Image branch after the tag has been read. The attribute
    # callbacks supply the parsed XML strings and the default numeric alpha.
    def attribute(r):
        key = e.literal(r[5])
        value = page['image'].get(key)
        if value is None:
            check(key=='imageName','unexpected absent attribute')
            r[2] = 0
        else:
            p = 0x5100+64*('capTexture','imageType','tile').index(key)
            b = value.encode('ascii')+b'\0'
            m.mem[p:p+len(b)] = b
            r[2] = p
    def alpha(r):
        check(e.literal(r[5])=='alpha' and 'alpha' not in page['image'],'alpha attribute')
        r[2] = r[6]
    m.hooks = {0x1331c0:strcmp,0x132e50:strcmp,0xc3e520:attribute,
               0xc3e550:alpha,0x1009d0:lambda r:None}
    m.mem[0x5000:0x5006] = b'Image\0'
    m.store(IMAGE+0x94,0xc9e538)
    m.run(0xc0e418,registers={16:0x5000,17:IMAGE,5:0xca0000},stop=0xc0e760)
    ids = [m.read(IMAGE+offset) for offset in (0x58,0x50)]
    check(m.read(IMAGE+0x48)==1 and m.read(IMAGE+0x70)==0x3f800000, 'horizontal mode')
    check(ids==[0x94,0xa7], 'Station image resolver')
    raw = (DISC/'DATA/TEXTURES.TXT').read_bytes()
    m.mem[0x1000:0x1000+len(raw)] = raw[2:]+bytes(2)
    for p,v in ((UI+0x18,0x1000),(UI+0x48,RASTER),(UI+0x50,DICT),
                (IMAGE+0x24,OWNER),(OWNER+0x18,CONTEXT)):
        m.store(p,v)
    m.run(0xc0a9d0,IMAGE,*page['xy'])
    m.run(0xc0aa58,IMAGE,*page['wh'])
    m.hooks = {0x809378:lambda r:r.__setitem__(2,len(raw)//2-1),
               0x8e0ad8:lambda r:r.__setitem__(2,0x3000),
               0x130b70:lambda r:m.store(r[4],0,r[6])}
    check(m.run(0x8c0660,UI+0x10)==0,'texture table fixup')
    keys = mount_dictionary(m)
    lookups, calls, labels = [], [], []
    def icon(r):
        dest,n,fmt,name = r[4:8]
        path = e.literal(fmt).encode('ascii') % bytes(m.mem[name:m.mem.index(0,name)])
        check(len(path)<n, 'icon capacity')
        m.mem[dest:dest+len(path)+1] = path+b'\0'
        r[2] = len(path)
    def blit(r):
        check(r[4]==RASTER, 'raster argument')
        vectors = [list(struct.unpack_from('<2i',m.mem,p)) for p in r[7:10]]
        calls.append(dict(key=f'{keys[r[5]-1]:08x}',flags=r[6],xy=vectors[0],
                          origin=vectors[1],size=vectors[2],blend=r[10],alpha=m.f[12]))
        r[2] = 0
    def text(r):
        labels.append([r[6],r[7]])
        r[2] = 0
    m.hooks = {0x809140:icon,0x81d2c8:blit,0x8c4078:text}
    m.watch[0x800618] = lambda r:lookups.append(f'{r[5]&0xffffffff:08x}')
    m.run(m.read(m.read(IMAGE+0x94)+0x3c),IMAGE)
    check({0xc0acfc,0x8c1c18,0x8c1958,0x8c1728}<=m.visited, 'bar path')
    check(lookups==['f8609d05','77a79c3c','f8609d05'] and len(calls)==2, 'lookup and draw count')
    return dict(ids=ids,lookups=lookups,keys=len(keys),draws=calls,label_positions=labels,
                image_label=e.literal(0xc9e530),ee_steps=m.steps,
                setup_sites=[f'{a:08x}' for a in (0xc0e4f0,0xc0aa50,0xc0e59c,0xc0aab8,0xc0aac8)
                             if a in m.visited])


class TerminalEE(FrameEE):
    """Map the one NTGUI2 BSS word read by this wrapper separately from Frontiers."""
    def read(self, addr, n=4):
        if (addr,n)==(RESPONSE,4):
            return self.reply
        return super().read(addr,n)


def card(e):
    data = (DISC/'NTGUI2.ELF').read_bytes()
    check(sha256(data).hexdigest()==NT_HASH,'NTGUI2 revision')
    (base,offset,image), = segments(data)
    check((base,offset)==(0x100000,0x1000),'NTGUI2 segment')
    targets = {WRAPPER,0x08000000|WRAPPER>>2,0x0c000000|WRAPPER>>2}
    refs = [base+i for i in range(0,len(image)-3,4) if word(image,i) in targets]
    m = TerminalEE(e)
    m.words = {pc:word(image,pc-base) for pc in range(WRAPPER,0x17a8cc,4)}
    calls, diagnostics, results = [], [], []
    def rpc(r):
        check(r[4:12]==[0x10e47c0,0x35,0,REQUEST,48,RESPONSE,4,0] and m.read(r[29])==0,
              'NTGUI2 request shape')
        calls.append(r[4:12])
        r[2] = transport
    def log(r):
        pos = r[4]-base
        diagnostics.append(image[pos:image.index(0,pos)].decode('ascii'))
        r[2] = 0
    m.hooks = {0x1adc08:rpc,0x1acc20:log}
    for transport, reply in ((0,0),(0,0x5a123456),(0,0xfffffffc),(-9,0x5a123456)):
        m.reply = reply
        result = m.run(WRAPPER)
        check(result==(reply if not transport else 0xffffffff),'NTGUI2 wrapper result')
        results.append([transport,reply,result])
    check(len(calls)==4 and diagnostics==['sceMcUdCheckNewCard RPC faild\n'], 'diagnostic')
    return dict(sha256=NT_HASH,entry=f'{WRAPPER:08x}',references=refs,
                rpc=calls[0],transport_reply_result=results,diagnostics=diagnostics,steps=m.steps)


def report():
    e = UIEvidence()
    page = pages(e)
    return dict(page=page,draw=draw(e,page),ntgui2=card(e))


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true',help='create missing report')
    args = cli.parse_args()
    result = report()
    dest = OUT/'platform_crosscheck.json'
    raw = (json.dumps(result,indent=2)+'\n').encode()
    if args.write and not dest.exists():
        dest.write_bytes(raw)
    check(raw==dest.read_bytes(),'platform report mismatch')
    print(result)
