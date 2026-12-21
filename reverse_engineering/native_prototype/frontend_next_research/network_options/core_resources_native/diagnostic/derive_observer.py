"""Derive a compact passive observer from the retained working NLC observer."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[3]
SOURCE=NATIVE/'ntgui_lifecycle_link/candidate_b'
pins={}
def replace_once(text,old,new):
    assert old in text,old
    return text.replace(old,new)
for name in ('adapter.py','verify_run.py'):
    source=SOURCE/name;text=source.read_text();pins[str(source)]=hashlib.sha256(source.read_bytes()).hexdigest()
    text=text.replace('NLC1-20260913-B','CRS1-20260913-A').replace('0x31434c4e','0x31535243').replace('nlc_observer.memory.bin','crs_observer.memory.bin')
    if name=='adapter.py':
        text=replace_once(text,"if not 1<=len(pin['fixtures'])<=16:","if len(pin['fixtures'])!=2:")
        text=replace_once(text,"w[6]>16","w[6]>2")
        start=text.index('            begin,end,case=0,min(32,len(host)),None')
        end=text.index("            ap=path/'first_failure_actual.bin'",start)
        text=text[:start]+"            begin=offset//4*4;end=min(begin+4,len(host));case=offset//4\n"+text[end:]
        text=text.replace('Actual target lifecycle/object/provider records versus original-instruction fixtures. Controlled virtual/resource services remain explicit; no full screen or PS2 pixel/timing equivalence.',
                          'Actual native table and 135,428 sine/cosine cases compared with original-instruction outputs. Table bytes are an original-derived runtime resource; no complete interface or PS2 runtime/timing claim.')
    else:
        text=replace_once(text,"RUNS=HERE.parents[1]/'xemu_test/runs'","RUNS=HERE.parents[3]/'xemu_test/runs'")
        text=replace_once(text,"['hooks', 'packets_0', 'packets_1', 'packets_2', 'packets_3', 'packets_4', 'properties_0', 'properties_1', 'properties_2']","['table', 'lookups']")
        text=replace_once(text,'(2,9,0,6)','(2,2,0,6)')
        text=replace_once(text,"len(current['records'])==9 and len(pin['fixtures'])==9","len(current['records'])==2 and len(pin['fixtures'])==2")
        text=replace_once(text,'(0x31535243,2,80,6,2,2,9,0,total_expected)','(0x31535243,2,80,6,2,2,2,0,total_expected)')
        text=replace_once(text,"len(proof['fixtures'])==9","len(proof['fixtures'])==2")
        text=replace_once(text,"media_b/archive_manifest.json","media_a/archive_manifest.json")
        text=text.replace('Actual complete hook, shared packet and property-lifecycle images and events equal original-instruction expectations. Controlled method/resource services remain explicit; no full scene graph or PS2 framebuffer equivalence.',
                          'Actual native complete table plus 135,428 angle lookups equal original-instruction outputs. Precomputed resource initialization timing is unverified. No full scene or original PS2 runtime claim.')
    (HERE/name).write_text(text)
(HERE/'observer_derivation.json').write_text(json.dumps(dict(source_pins=pins,outputs={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in ('adapter.py','verify_run.py')},
    changes='Independent CRS build/magic identity, two contiguous fixtures, generic word failure records and exact verifier counts. Same passive ownership/guard/QMP transcript checks.'),indent=2)+'\n')
print('Derived Core observer and independent verifier.')
