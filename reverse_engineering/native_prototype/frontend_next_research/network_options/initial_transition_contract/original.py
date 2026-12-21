"""Original initial transition with explicit non-animation service boundaries."""
from source import Machine,load,signed
POOL=0x10af980;LOCKS=0x10bdd50;BLOCKED=0x10bde50
ROOT=0x60000;SCREEN=0x61000;SIDEBAR=0x62000
LABELS=[0x63000+i*0x1000 for i in range(4)];ROWS=[0x68000+i*0x1000 for i in range(4)]
def u(x):return x&0xffffffff
def s(x):return signed(x,32)
class Original:
    def __init__(self,geometry,selected=0,device=-1,flags=0,footer=(0,0)):
        words,datas,self.pins=load();self.m=Machine(words);self.events=[];self.geometry=geometry.copy()
        self.selected=selected;self.device=device;self.flags=flags;self.instructions=0;self.opacity={};self.visible={}
        m=self.m;m.api=self.api;m.zero(POOL,256*180);m.zero(LOCKS,0x104)
        for address in (0x1b6b44,0x1c0920,0x10c7554,0x1c08b4,0x1c08b8):m.zero(address,4)
        for address,value in ((0x1b8d2c,ROOT),(0x10c7508,SCREEN),(0x1b6d7c,SIDEBAR),
            (0x1bf094,0),(0x1bf0a0,0x1c0888),(0x1b6104,flags),(0x1b8cf0,footer[0]),(0x1b8cf8,footer[1])):m.store(address,4,value)
        m.zero(0x10bde84,8)
        for i,label in enumerate(LABELS):m.store(0x10c7510+i*4,4,label);m.store(0x10c7520+i*4,4,ROWS[i])
        for target in geometry:m.zero(target,0x200);m.store(target+0xa4,4,0);self.visible[target]=0
        for address,payload in datas.items():
            for i,value in enumerate(payload):m.store(address+i,1,value)
    def invoke(self,address,*args):
        result=self.m.invoke(address,*args);self.instructions+=self.m.steps;return result
    def api(self,address):
        m=self.m;a,b,c,d=[u(r) for r in m.r[4:8]]
        if address in(0x14cc14,0x14ccc0):
            pair=self.geometry[a][:2] if address==0x14cc14 else self.geometry[a][2:]
            m.store(b,4,pair[0]);m.store(c,4,pair[1])
        elif address==0x14c93c:
            props=tuple((m.load(b+i*16,4),signed(m.load(b+i*16+8,8),64)) for i in range(c))
            if a==ROOT:self.events.append(('root_enabled',props[0][1]))
            else:
                self.events.append(('properties',a,props));g=list(self.geometry[a])
                for key,value in props:
                    if key in(9,11,14,16):g[(9,11,14,16).index(key)]=value
                self.geometry[a]=tuple(g)
        elif address==0x14d070:self.opacity[a]=s(b);self.events.append(('opacity',a,s(b)))
        elif address==0x152268:self.events.append(('capture_release',))
        elif address==0x152360:self.visible[a]=m.load(a+0xa4,4);self.events.append(('redraw',a))
        elif address==0x11e130:self.events.append(('reset_controls',))
        elif address==0x11e168:m.zero(0x10bde84,8);self.events.append(('shared_fade',a,b))
        elif address==0x11b760:m.r[2]={2:11,3:22}[a];self.events.append(('config',a))
        elif address==0x10c530:self.events.append(('audio_setup',a,b,c,d))
        elif address==0x117e88:self.events.append(('task_init',b,c,d,u(m.r[8])))
        elif address==0x117ea8:m.r[2]=0x73000;self.events.append(('task_register',))
        elif address==0x145e20:
            # Signed result occupies the full lower64 GPR for the caller's BGEZ.
            m.r[2]=self.device&((1<<64)-1);self.events.append(('device_query',))
        elif address==0x13b480:self.events.append(('setting_delete',a))
        elif address==0x10a218:self.events.append(('footer_update',a,b,c))
        elif address==0x13b438:
            assert (a,b)==(0x4fc6e0,0);m.r[2]=self.selected;self.events.append(('selection_read',))
        else:raise AssertionError(('Unmodelled original transition service',hex(address)))
    def begin(self):self.events.clear();self.invoke(0x137108,5)
    def tick(self):
        self.events.clear();self.invoke(0x105550);self.invoke(0x11aad8)
    def snapshot(self):
        m=self.m;records=[]
        for i in range(256):
            w=[m.load(POOL+i*180+j*4,4) for j in range(45)]
            # Original constructor leaves starting geometry undefined until start.
            if not w[0]:w=[0]*45
            elif s(w[6])<=s(w[2]):w[8:12]=[0]*4
            records.append(w)
        return dict(records=records,locks=[m.load(LOCKS+i,1) for i in range(256)],blocked=m.load(BLOCKED,4),
            geometry=self.geometry.copy(),opacity=self.opacity.copy(),visible=self.visible.copy(),
            selected=m.load(0x1b6b44,4),deferred=m.load(0x1c0920,4),task=m.load(0x10c7554,4),
            allow=m.load(0x1c08b4,4),busy=m.load(0x1c08b8,4),events=self.events.copy())
