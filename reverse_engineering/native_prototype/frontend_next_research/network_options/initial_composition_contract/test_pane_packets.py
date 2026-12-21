"""Actual pane packet writers; source GS metadata lookup is an explicit service."""
from pathlib import Path
import itertools,json
from original_runner import Machine
HERE=Path(__file__).resolve().parent
OBJ=0x2100000
rows=[];steps=checks=0
for entry,blend,context in itertools.product((0x167340,0x167540),(0,1),(0,1)):
    m=Machine(include=((0x167340,0x167710),(0x16fbf4,0x16fc4c),(0x1701c8,0x170370),(0x170518,0x1705dc)))
    m.zero(OBJ,0x6000);m.store(OBJ+0x5dc,4,blend);m.store(0x5036fc,4,context);table={};p=0x1c819a
    while m.load(p,1)!=255:
        key=m.load(p,1);count=m.load(p+1,1);table[key]=p;p+=2+count*3
    def api(a):
        assert a==0x170370,hex(a);key=m.r[4]&127;assert key in table;m.r[2]=table[key];m.events.append(key)
    m.api=api;_,count=m.invoke(entry,OBJ);steps+=count
    if entry==0x167340:
        pairs=[(m.load(OBJ+0x930+i*16+8,8),m.load(OBJ+0x930+i*16,8))for i in range(33)]
        expected=[(0xc7,13),(0x88,(255<<14)|(255<<34)),(0xc2,(128<<32)|0x44),(0x49,0),(0,0x10d|(blend<<6)|(context<<9))]+[(reg,0)for _ in range(14)for reg in(1,5)]
        assert(m.load(OBJ+0x920,8),m.load(OBJ+0x928,8))==(0x1000000000008021,14)
        assert pairs==expected,(pairs,expected);checks+=len(pairs)*2+2
    else:
        pairs=[(m.load(OBJ+0xb50+i*16+8,8),m.load(OBJ+0xb50+i*16,8))for i in range(25)]
        expected=[(0,0x10d|(blend<<6)|(context<<9))]+[(reg,0)for _ in range(12)for reg in(1,5)]
        assert(m.load(OBJ+0xb40,8),m.load(OBJ+0xb48,8))==(0x1000000000008019,14)
        assert pairs==expected,(pairs,expected);checks+=len(pairs)*2+2
        for dest in(0xce0,0xe80,0x1020):
            assert m.bytes(OBJ+dest,0x1a0)==m.bytes(OBJ+0xb40,0x1a0);checks+=0x1a0
    rows.append(dict(entry=entry,blend=blend,context=context,pairs=pairs,metadata_lookups=m.events,instructions=count))
report=dict(status='passed',cases=len(rows),compared_fields_or_bytes=checks,original_instructions=steps,rows=rows,
    scope='Original packet construction including original vararg stack fields and GS bit packing; metadata-table lookup supplied exactly from ELF. No DMA execution, active flag selection, vertex coordinates, pane interpolation or rasterization claim.')
(HERE/'pane_packet_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_fields_or_bytes','original_instructions')}))
