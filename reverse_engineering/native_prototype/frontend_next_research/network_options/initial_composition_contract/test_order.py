"""Original linked-list move-to-tail and actual filtered child draw walk."""
from pathlib import Path
import itertools,json
from original_runner import Machine
HERE=Path(__file__).resolve().parent
ROOT=0x2100000;NODES=[0x2200000+32*i for i in range(4)];WIDGETS=[0x2300000+0x1000*i for i in range(4)]
CASES=[];steps=checks=0
for selected,excluded,packet_mode in itertools.product(range(-1,4),range(-1,4),(0,1)):
    m=Machine(include=((0x14fa50,0x14faa4),(0x152720,0x152770),(0x150054,0x1501a0)))
    m.zero(ROOT,0x900);m.zero(0x2400000,0x120);m.store(0x502f28,4,packet_mode)
    sentinel=ROOT+0x840;chain=[sentinel]+NODES
    for i,node in enumerate(chain):
        m.zero(node,24);m.store(node+8,4,chain[(i+1)%len(chain)]);m.store(node+12,4,chain[(i-1)%len(chain)])
        if i:m.store(node,4,1);m.store(node+16,4,WIDGETS[i-1])
    m.store(ROOT+0x854,4,len(NODES))
    for i,w in enumerate(WIDGETS):
        m.zero(w,0xb0);m.store(w+0xa4,4,1);m.store(w+0xa8,4,int(i!=excluded));m.store(w+0x4c,4,0x2400000)
    ordered=list(WIDGETS)
    if selected>=0:ordered.append(ordered.pop(selected))
    _,n=m.invoke(0x14fa50,ROOT,WIDGETS[selected]if selected>=0 else 0x2700000);steps+=n
    got=[];node=m.load(sentinel+8,4)
    while node!=sentinel:
        got.append(m.load(node+16,4));node=m.load(node+8,4);assert len(got)<=4
    assert got==ordered;checks+=4
    def api(a):
        if a==0x171828:m.events.append(('packet',m.r[4]))
        elif a==0x14c778:m.events.append(('draw',m.r[4]))
        elif a==0x14b164:m.r[2]=0 # Controlled child class is not a container.
        else:raise AssertionError(('unmodelled service',hex(a)))
    m.api=api;_,n=m.invoke(0x150054,ROOT);steps+=n
    expected=[('packet',ROOT+(0x630 if packet_mode else 0x680)+0xa0)]+[('draw',w)for w in ordered if excluded<0 or w!=WIDGETS[excluded]]+[('packet',ROOT+0x7c0)]
    assert m.events==expected,(selected,excluded,packet_mode,m.events,expected);checks+=len(expected)
    CASES.append(dict(selected=selected,excluded=excluded,packet_mode=packet_mode,events=m.events))
# All three actual skip fields independently, and disabled traversal flag.
for off in('node',0xa4,0xa8,'parent'):
    m=Machine(include=((0x150054,0x1501a0),));m.zero(ROOT,0x900);m.zero(0x2400000,0x120);m.store(0x502f28,4,0)
    sentinel=ROOT+0x840;node=NODES[0];w=WIDGETS[0];m.zero(node,24);m.zero(w,0xb0)
    m.store(sentinel+8,4,node);m.store(node+8,4,sentinel);m.store(node,4,int(off!='node'));m.store(node+16,4,w)
    m.store(ROOT+0x854,4,int(off!='parent'));m.store(w+0xa4,4,int(off!=0xa4));m.store(w+0xa8,4,int(off!=0xa8));m.store(w+0x4c,4,0x2400000)
    m.api=lambda a:m.events.append((a,m.r[4]))
    _,n=m.invoke(0x150054,ROOT);steps+=n;assert all(a==0x171828 for a,_ in m.events);assert len(m.events)==2;checks+=3
    CASES.append(dict(excluded_field=off,events=m.events))
report=dict(status='passed',cases=len(CASES),compared_fields=checks,original_instructions=steps,rows=CASES,
    scope='Real original list mutation and forward draw walk, including node/widget visibility and parent traversal flags. Packet enqueue and child rendering are recorded services; class query is explicitly controlled false.')
(HERE/'order_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_fields','original_instructions')}))
