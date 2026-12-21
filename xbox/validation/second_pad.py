"""Another private input device for a second xemu running on the same PC.

Use the installed ViGEm bus with a DS4 report so SDL can bind the two
devices by distinct GUIDs. Do not change any machine settings or real pad.
"""
import ctypes as c
from pathlib import Path
import time
from xemu_smoke import NATIVE
from virtual_pad import make_report

class Report(c.Structure):
    _fields_=[('lx',c.c_uint8),('ly',c.c_uint8),('rx',c.c_uint8),('ry',c.c_uint8),
              ('mask',c.c_uint16),('special',c.c_uint8),('lt',c.c_uint8),('rt',c.c_uint8)]

class SecondPad:
    def __init__(self):
        arch='x64' if c.sizeof(c.c_void_p)==8 else 'x86'
        path=NATIVE/'xemu_test/vendor/vgamepad_source/vgamepad/win/vigem/client'/arch/'ViGEmClient.dll'
        self.lib=c.CDLL(str(path.resolve(strict=True)))
        p,u=c.c_void_p,c.c_uint32
        for name,args,result in [('alloc',[],p),('free',[p],None),('connect',[p],u),('disconnect',[p],None),
            ('target_ds4_alloc',[],p),('target_free',[p],None),('target_add',[p,p],u),
            ('target_remove',[p,p],u),('target_ds4_update',[p,p,Report],u),
            ('target_get_vid',[p],c.c_uint16),('target_get_pid',[p],c.c_uint16)]:
            func=getattr(self.lib,'vigem_'+name)
            func.argtypes,func.restype=args,result
        self.pool=self.target=None
        self.attached=self.connected=False
        try:
            self.pool=self.lib.vigem_alloc()
            if not self.pool:raise MemoryError('private pad allocation')
            self.check(self.lib.vigem_connect(self.pool))
            self.connected=True
            self.target=self.lib.vigem_target_ds4_alloc()
            if not self.target:raise MemoryError('private pad allocation')
            self.check(self.lib.vigem_target_add(self.pool,self.target))
            self.attached=True
            self.set()
        except BaseException:
            self.close()
            raise

    @staticmethod
    def check(code):
        if code!=0x20000000:raise RuntimeError(f'Private pad returned {code:x}')

    def set(self,buttons=(),**axes):
        r=make_report(buttons,**axes)
        hat={0:8,1:0,9:1,8:2,10:3,2:4,6:5,4:6,5:7}[r.buttons&15]
        mask=hat
        for k,bit in {'a':5,'b':6,'x':4,'y':7,'white':8,'black':9,
                      'back':12,'start':13,'lstick':14,'rstick':15}.items():
            if k in buttons:mask|=1<<bit
        def axis(x):return min(255,max(0,(32768+x)>>8))
        report=Report(axis(r.lx),axis(-r.ly),axis(r.rx),axis(-r.ry),mask,0,r.lt,r.rt)
        self.check(self.lib.vigem_target_ds4_update(self.pool,self.target,report))

    def identify(self,inventory):
        vid=self.lib.vigem_target_get_vid(self.target)
        pid=self.lib.vigem_target_get_pid(self.target)
        before=inventory.before
        end=time.monotonic()+9
        last=None
        while time.monotonic()<end:
            devices=inventory.devices()
            new=[d for d in devices if d['id'] not in {b['id'] for b in before}]
            if (len(new)==1 and all(b in devices for b in before) and
                new[0]['vendor']==vid and new[0]['product']==pid and
                all(new[0]['guid']!=b['guid'] for b in before)):
                if new[0]!=last:
                    last=new[0];first=time.monotonic()
                elif time.monotonic()-first>.5:
                    return dict(owned=last,identified_by='unique new DS4 VID, PID, GUID')
            else:last=None
            time.sleep(.055)
        raise RuntimeError(f'No distinct new SDL pad ({len(new)} added).')

    def close(self):
        if self.attached:
            self.lib.vigem_target_remove(self.pool,self.target)
            self.attached=False
        if self.target:
            self.lib.vigem_target_free(self.target)
            self.target=None
        if self.connected:
            self.lib.vigem_disconnect(self.pool)
            self.connected=False
        if self.pool:
            self.lib.vigem_free(self.pool)
            self.pool=None
