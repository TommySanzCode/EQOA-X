"""Original complete initial-screen constructor with recorded widget services."""
from pathlib import Path
import json
from original_runner import Machine
HERE=Path(__file__).resolve().parent
ROOT=0x2100000
rows=[];steps=checks=0
for flags in(0,4):
    m=Machine(include=((0x136458,0x136700),));m.store(0x1b8d2c,4,ROOT);m.store(0x1b6104,4,flags);m.zero(0x10c7508,0x50)
    created=[]
    def create(a,kind,parent,rect,text=None):
        ident=0x2300000+len(created)*0x1000;created.append(dict(id=ident,kind=kind,parent=parent,rect=rect,text=text));m.r[2]=ident
        m.events.append(('create',ident))
        return ident
    def api(a):
        if a==0x11b760:
            word=m.r[4];m.events.append(('dictionary',word));m.r[2]=0x3000000+word*256
        elif a==0x110468:
            create(a,'screen',ROOT,[0,75,640,298],m.r[4]);m.store(m.r[5],4,0x2900000)
        elif a in(0x1102f8,0x10f140,0x10f878):
            rect=[m.load(m.r[5]+i*4,4)for i in range(4)]
            text=None if a==0x1102f8 else m.r[6]if a==0x10f878 else m.r[10]
            ident=create(a,{0x1102f8:'shell',0x10f140:'action',0x10f878:'label'}[a],m.r[4],rect,text)
            if a==0x10f140:
                created[-1]['raw_action_args']=[m.f[12]]+[m.r[i]for i in range(6,10)]+[m.r[11],m.load(m.r[29],8)]
        elif a==0x14c93c:m.events.append(('properties',m.r[4],m.props(m.r[5],m.r[6])))
        elif a==0x14ca54:m.events.append(('event',m.r[4],m.r[5],m.r[6],m.r[7]))
        elif a==0x10db58:m.events.append(('help',m.r[4],m.r[5]))
        elif a==0x14cfb8:m.events.append(('hide',m.r[4]))
        elif a==0x137358:m.events.append(('hide_common_helpers',))
        else:raise AssertionError(('unmodelled service',hex(a)))
    m.api=api;_,count=m.invoke(0x136458);steps+=count
    assert len(created)==19
    screen=created[0];assert screen['kind']=='screen'and screen['text']==0x3000000+0x8e*256;checks+=2
    for row in range(4):
        outer,action,label_shell,label=created[1+row*4:5+row*4]
        assert outer['rect']==[144,64+44*row,352,40]and outer['parent']==screen['id']
        assert action['rect']==[16,6,320,28]and action['parent']==outer['id']and action['text']==0x4fc6c0
        assert label_shell['rect']==[16,6,320,28]and label_shell['parent']==outer['id']
        assert label['rect']==[0,0,320,28]and label['parent']==label_shell['id']and label['text']==0x3000000+(0x8f+row)*256
        assert action['raw_action_args']==[0,0,1,1,0,0x4fc6d0,0x1b6bb0],action['raw_action_args']
        assert ('properties',label_shell['id'],[(0x11,0)])in m.events
        for ev,callback in((0x58,0x136e68),(6,0x136d68),(7,0x136d30)):
            assert ('event',action['id'],ev,callback,row)in m.events
        assert ('help',action['id'],0x3000000+(row+(0x97 if flags&4 else 0x93))*256)in m.events
        assert [m.load(a+row*4,4)for a in(0x10c7520,0x10c7530,0x10c7510,0x10c7540)]==[x['id']for x in(outer,action,label_shell,label)]
        checks+=20
    auxiliary,auxlabel=created[-2:]
    assert auxiliary['rect']==[0,0,320,28]and auxiliary['parent']==ROOT
    assert auxlabel['rect']==[0,0,320,28]and auxlabel['parent']==auxiliary['id']and auxlabel['text']==0x4fc6c0
    assert m.events[-2:]==[('hide',auxiliary['id']),('hide_common_helpers',)];checks+=5
    rows.append(dict(flags=flags,created=created,events=m.events,instructions=count))
report=dict(status='passed',cases=len(rows),compared_fields=checks,original_instructions=steps,rows=rows,
    scope='Whole original136458 constructor with recorded common-wrapper and dictionary services; source wrappers are checked separately. IDs, local rectangles, event registrations and source dictionary indices execute. No allocation/rendering or animation timing claim.')
(HERE/'initial_tree_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_fields','original_instructions')}))
