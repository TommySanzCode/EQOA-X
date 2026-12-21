"""Trace STATION's PAK selection and XML fallback under supplied file services."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.frame_ee import FrameEE
from tools.platform_crosscheck import pages
from tools.ui_gap import UIEvidence, DISC, OUT, STATION, unpack_pak, check

OWNER, PAGE, QUERY, BUFFER, HEAP = 0x10000,0x15000,0x18000,0x20000,0x50000
ROOT = OWNER+0xc4c
PAK = 'STATION.PAK'
LOGIN = 'DATA/LOGIN.XML'
RANGES = ((0xc13524,0xc136ac),(0xc153f8,0xc15408),(0xc14a50,0xc14b1c),
          (0xc0db78,0xc0db8c),(0xc0fb08,0xc0fc28),(0xc2b7d8,0xc2c2a0),
          (0xc2c2a0,0xc2c2c8),(0x8021a8,0x8023d0),(0x802e50,0x802e70),
          (0x803058,0x80318c),(0x809140,0x809180),(0x809220,0x809240),
          (0x135598,0x1355ec),(0x132e50,0x132f04),(0x135008,0x1350cc),
          (0x134040,0x1340ac))


def digest(data):
    return sha256(data).hexdigest()


def inventory():
    with (OUT/'inventory.tsv').open(encoding='utf8') as rows:
        entries = {r['path']:r for r in csv.DictReader(rows,delimiter='\t')}
    check(len(entries)==250,'disc inventory')
    for name in (PAK,LOGIN):
        check(digest((DISC/name).read_bytes())==entries[name]['sha256'],'disc file mismatch')
    return entries


class PageLoad:
    """Private guest heap, supplied device and library services, observed XML input."""
    def __init__(self,e,disc,card=None,disc_pak=True):
        self.disc,self.card,self.disc_pak = disc,card,disc_pak
        self.heap = HEAP
        self.opens,self.documents,self.pages,self.events = [],[],[],[]
        self.data,self.pos = b'',0
        self.m = m = FrameEE(e)
        m.words = {pc:e.read(pc) for lo,hi in RANGES for pc in range(lo,hi,4)}
        for addr in (0x100000,STATION):
            segment = e.loads[addr]
            if len(m.mem)<addr+len(segment):
                m.mem.extend(bytes(addr+len(segment)-len(m.mem)))
            m.mem[addr:addr+len(segment)] = segment
            m.code.append(range(addr,addr+len(segment)))
        check(m.read(0x8e4f28)==0,'expected CD branch')
        m.hooks = {pc:(lambda r,pc=pc:self.service(pc,r)) for pc in
                   (0x804398,0x1008d8,0x100920,0x1009d0,0xc95598,0x8e0ad8,
                    0x1309bc,0x130b70,0x131470,0x133478,0x1338a8,
                    0x808d68,0x11b5c0,0x11ae38,0x11ba60,0x8024e0,0x802538,
                    0x8025a0,0x802410,0xc0fc28,0xc0c408,0xc13ef0)}
        for pc,name in ((0xc13560,'card unpack'),(0xc13680,'disc unpack'),
                        (0xc136a4,'initial login'),(0xc15400,'repeat login'),
                        (0xc14aa4,'archive entry'),(0xc14ae4,'fallback')):
            m.watch[pc] = lambda r,name=name:self.events.append(name)
        check(m.run(0xc2be38,ROOT)==ROOT,'station archive root')

    def alloc(self,n):
        p = self.heap
        self.heap += (n+63)&~63
        check(0<n and self.heap<0x300000,'bounded heap')
        return p

    def text(self,p):
        return bytes(self.m.mem[p:self.m.mem.index(0,p)])

    def service(self,pc,r):
        a,b,n,f = r[4:8]
        m = self.m
        r[2] = 0
        if pc==0x804398:
            check((self.text(a),b,n)==(b'station.pak',BUFFER,0x32000),'card read arguments')
            if self.card is None:
                r[2] = -2
            elif self.card==-1:
                r[2] = -1
            else:
                check(0<len(self.card)<=n,'injected PAK size')
                m.mem[b:b+len(self.card)] = self.card
                r[2] = len(self.card)
        elif pc in (0x1008d8,0xc95598,0x8e0ad8):
            r[2] = self.alloc(a)
        elif pc==0x100920:
            check(a==64,'aligned read buffer')
            r[2] = self.alloc(b)
        elif pc in (0x1009d0,0x131470,0x802410):
            pass
        elif pc in (0x1309bc,0x130b70):
            check(0x1000<=a and 0<n<=0x32000 and a+n<=0x380000,'buffer write')
            if pc==0x130b70:
                check(b==0,'fill')
                m.mem[a:a+n] = bytes(n)
            else:
                check(0x1000<=b and b+n<=0x380000,'buffer read')
                m.mem[a:a+n] = m.mem[b:b+n]
            r[2] = a
        elif pc==0x133478:
            data = self.text(a)+b'\0'
            r[2] = self.alloc(len(data))
            m.mem[r[2]:r[2]+len(data)] = data
        elif pc==0x1338a8:
            r[2] = len(self.text(a))
        elif pc==0x808d68:
            fmt = self.text(n)
            check(fmt==b'%s\\%s;1' and b==256,'disc format')
            value = fmt % (self.text(m.read(f,8)),self.text(m.read(f+8,8)))
            check(len(value)<b,'filename buffer')
            m.mem[a:a+len(value)+1] = value+b'\0'
            r[2] = len(value)
        elif pc==0x11b5c0:
            r[2] = 2
        elif pc==0x11ba60:
            r[2] = 0
        elif pc==0x11ae38:
            path = self.text(b).decode('ascii')
            check(path.endswith(';1'),'CD version')
            name = path[:-2].replace('\\','/').lstrip('/')
            found = name in self.disc and (name!=PAK or self.disc_pak)
            self.opens.append(dict(request=path,matched=found))
            if found:
                check(name in (LOGIN,PAK),'unexpected disc request')
                self.data = (DISC/name).read_bytes()
                self.pos = 0
                m.store(a,int(self.disc[name]['sector']))
                m.store(a+4,len(self.data))
                r[2] = 1
        elif pc==0x8024e0:
            check(b==0 and n in (1,2),'seek')
            self.pos = len(self.data) if n==2 else 0
        elif pc==0x802538:
            r[2] = self.pos
        elif pc==0x8025a0:
            check(self.pos==0 and n==len(self.data),'whole file read')
            m.mem[b:b+n] = self.data
            self.pos += n
            r[2] = n
        elif pc==0xc0fc28:
            self.documents.append(dict(size=n,sha256=digest(m.mem[b:b+n])))
            r[2] = PAGE
        elif pc==0xc0c408:
            check(a==PAGE,'page object')
            self.name = self.text(b).decode('ascii')
        elif pc==0xc13ef0:
            check(a==OWNER and b==PAGE,'publish')
            self.pages.append(self.name)
        else:
            raise AssertionError(hex(pc))

    def start(self):
        stop = 0xc13584 if self.card==-1 else 0xc136ac
        self.m.run(0xc13524,registers={20:OWNER,21:BUFFER},stop=stop)
        return self

    def repeat(self):
        self.m.run(0xc153f8,registers={17:OWNER},stop=0xc15408)
        return self

    def path(self,name):
        data = name.encode('ascii')+b'\0'
        check(len(data)<256,'path length')
        self.m.mem[QUERY:QUERY+len(data)] = data
        return QUERY

    def summary(self):
        return dict(events=self.events,files=self.opens,documents=self.documents,
                    published_with_stub=self.pages,instructions=self.m.steps,pcs=len(self.m.visited))


def literals(e):
    """Only contiguous ASCII and UTF-16LE strings in file-backed linked segments."""
    hits = []
    for base,block in sorted(e.loads.items()):
        for match in re.finditer(rb'(?i)[\x20-\x7e]{0,80}login\.xml',block):
            hits.append([f'{base+match.start():08x}',match.group().decode('ascii')])
        check('login.xml'.encode('utf-16-le') not in block.lower(),'wide login.xml')
    check(hits==[['00c9fe28','data/ui/login.xml']],'linked page references')
    return dict(segments=len(e.loads),ascii=hits,utf16le=[])


def verify_tree(t,raw):
    def lookup(name):
        return t.m.run(0xc2c060,ROOT,t.path(name))

    count = 0
    for name,_,payload in unpack_pak(raw):
        entry = lookup(name)
        check(entry!=0,name)
        addr = t.m.run(0xc2b938,entry)
        size = t.m.run(0xc2b940,entry)
        check(size==len(payload) and t.m.mem[addr:addr+size]==payload,name)
        count += 1
    check(count==25,'archive file count')
    check(lookup('data/ui/login.xml')==lookup('/DATA/UI/LOGIN.XML')!=0,'path lookup')
    check(lookup('data/login.xml')==0,'archive alias')
    return dict(entries_verified=count,sha256=digest(raw),standalone_alias=False)


def report():
    e = UIEvidence()
    disc = inventory()
    page = pages(e)
    raw = (DISC/PAK).read_bytes()
    standalone = (DISC/LOGIN).read_bytes()
    packed_doc = dict(size=page['packed_size'],sha256=page['packed_sha256'])
    loose_doc = dict(size=len(standalone),sha256=digest(standalone))
    results = {}

    def scenario(label,card,disc_pak,expected,paths):
        t = PageLoad(e,disc,card,disc_pak).start()
        if card!=-1:
            t.repeat()
        check([(f['request'],f['matched']) for f in t.opens]==paths,label+' CD')
        check(t.documents==([expected]*2 if expected else []),label+' XML')
        check(t.pages==([page['station_literal']]*2 if expected else []),label+' pages')
        results[label] = t.summary()
        return t

    missing = [(r'\DATA\UI\LOGIN.XML;1',False)]*2
    t = scenario('disc',None,True,packed_doc,[(r'\\STATION.PAK;1',True)])
    tree = verify_tree(t,raw)
    scenario('no_archive',None,False,None,[(r'\\STATION.PAK;1',False)]+missing)
    scenario('card_minus_one',-1,True,None,[])
    scenario('card_copy',raw,True,packed_doc,[])

    # In-memory controls. A positive card read selects that archive even without login.xml.
    _,offset,payload = next(unpack_pak(raw))
    scenario('card_only_first_entry',raw[:offset+len(payload)],True,None,missing)
    name = page['station_literal'].encode('ascii')
    fixture = struct.pack('>I',len(name))+name+struct.pack('>I',len(standalone))+standalone
    scenario('synthetic_card_override',fixture,True,loose_doc,[])

    # The standalone path works if injected explicitly into the lower-level loader.
    t = PageLoad(e,disc)
    t.m.run(0xc14a50,OWNER,t.path('data/login.xml'))
    check(t.opens==[dict(request=r'\DATA\LOGIN.XML;1',matched=True)],'injected CD')
    check(t.documents==[loose_doc] and t.pages==['data/login.xml'],'injected document')
    results['injected_path'] = t.summary()
    return dict(literals=literals(e),archive=tree,scenarios=results)


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true',help='create missing report')
    args = cli.parse_args()
    dest = OUT/'plaque_audit.json'
    result = report()
    raw = (json.dumps(result,indent=2)+'\n').encode()
    if args.write and not dest.exists():
        with dest.open('xb') as output:
            output.write(raw)
    check(raw==dest.read_bytes(),'plaque audit mismatch')
    print(result['archive'],len(result['scenarios']),'scenarios')
