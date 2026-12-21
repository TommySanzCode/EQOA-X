"""Generate native property metadata directly from verified original ELF bytes."""
from pathlib import Path
import hashlib,json,struct
from original_properties import CLASSES,Machine
from source_tools import get
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parent/'widget_properties_native'
COPY4={0x152550,0x15255c,0x152568,0x152574,0x152590,0x1525b4,0x1525e8,0x152650,0x15265c}
KINDS={**{k:'Copy4'for k in COPY4},0x152580:'Shift4',0x1525a8:'Copy8',0x1525c0:'Indirect4',0x1525d0:'Indirect16',0x15260c:'Callback'}
def main():
    m=Machine();rows=[];steps=0
    for cls,c in CLASSES.items():
        steps+=m.sorted_tables(cls);entries=[]
        for p in sorted(c['properties'],key=lambda x:x['key']):
            kind=KINDS[p['setter']];default=p['default_address'];bits=0;indirect=bytes(16)
            if default:
                length=8 if kind=='Copy8'else 4
                bits=int.from_bytes(get(m.data,default,length),'little')
                if kind in('Indirect4','Indirect16'):
                    n=4 if kind=='Indirect4'else 16;indirect=get(m.data,bits,n)+bytes(16-n)
            entries.append(dict(key=p['key'],kind=kind,offset=p['destination'],has_default=int(bool(default)),default_bits=bits,default_indirect=indirect.hex(),setter=p['setter']))
        rows.append(dict(id=cls,parent=c['parent'],name=c['name'],object_bytes=c['object_bytes'],entries=entries))
    text=['// Generated from original metadata; never hand-edit.','namespace eqoa::ntgui_properties {']
    for c in rows:
        text.append('static const Entry entries_%x[]={'%c['id'])
        for e in c['entries']:
            values=','.join('0x%02x'%b for b in bytes.fromhex(e['default_indirect']))
            text.append('{%d,Kind::%s,%d,%d,0x%xULL,{%s}},'%(e['key'],e['kind'],e['offset'],e['has_default'],e['default_bits'],values))
        text.append('};')
    text.append('static const Class classes[]={')
    for c in rows:text.append('{0x%x,0x%x,%d,entries_%x,%d},'%(c['id'],c['parent'],c['object_bytes'],c['id'],len(c['entries'])))
    text+=['};','}'];NATIVE.mkdir(exist_ok=True);out=NATIVE/'metadata.inc';out.write_text('\n'.join(text)+'\n')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    report=dict(classes=rows,sorted_table_instructions=steps,original_elf_sha256=hashlib.sha256(m.data).hexdigest(),metadata_sha256=sha(out),generator_sha256=sha(Path(__file__)),scope='Read-only original class/property/default bytes, plus original qsort/comparator verification of each table. Does not execute class constructors, allocation or render hooks.')
    (HERE/'metadata.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(classes=len(rows),entries=sum(len(c['entries'])for c in rows),instructions=steps,metadata_sha256=sha(out))))
if __name__=='__main__':main()
