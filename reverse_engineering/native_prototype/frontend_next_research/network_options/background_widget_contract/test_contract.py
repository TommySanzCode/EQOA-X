"""Execute original packet/property instructions with explicit external boundaries.

No widget allocation, IO, DMA engine, GS rasterizer or display is emulated.
"""
from pathlib import Path
import itertools,json,struct,sys
from source_tools import HERE,ROOT,original,offset,program,registers,sha
sys.path.insert(0,str(HERE.parent/'font_render_contract'))
from test_context import Machine as ContextMachine,MASK,signed
GP=0x50a7f0;OBJ=0x40000;IMAGE=0x900000;ROOT_WIDGET=0x60000
ORIGINAL=original();REGISTERS=registers(ORIGINAL)
class Machine(ContextMachine):
    def run(self):
        pc=self.base
        while pc in self.words:
            assert self.steps<30000,hex(pc)
            self.pc=pc;w=self.words[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31
            if op in (4,5,0x14,0x15,1,6,7,0x16,0x17):
                self.steps+=1;likely=op in (0x14,0x15,0x16,0x17)
                if op in (4,0x14):take=self.r[rs]==self.r[rt]
                elif op in (5,0x15):take=self.r[rs]!=self.r[rt]
                elif op==1:
                    assert rt in (0,1,2,3);take=(signed(self.r[rs],64)<0)==(rt%2==0);likely=bool(rt&2)
                elif op in(6,0x16):take=signed(self.r[rs],64)<=0
                else:take=signed(self.r[rs],64)>0
                if take or not likely:self.plain(self.words[pc+4])
                pc=pc+4+signed(w&65535,16)*4 if take else pc+8
            elif op in (2,3)or(op==0 and(w&63)in(8,9)):
                self.steps+=1;target=self.r[rs]if op==0 else((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)
                call=op==3 or(op==0 and(w&63)==9)
                if call:self.r[(w>>11)&31 if op==0 else 31]=pc+8
                self.plain(self.words[pc+4])
                if call:self.calltrace.append((target,self.r[4],self.r[5]))
                if target in self.words:pc=target
                elif call:self.api(target);pc+=8
                elif op==2:self.api(target);pc=self.r[31]
                else:pc=target
            else:self.plain(w);pc+=4
        return pc
    def __init__(self,p,a):
        super().__init__(p,a);self.original=ORIGINAL;self.calls=[];self.calltrace=[];self.regs=REGISTERS
    def load(self,a,n):
        a&=0xffffffff
        try:pos=offset(self.original,a,n);base=self.original[pos:pos+n]
        except ValueError:base=bytes(n)
        return sum(self.mem.get(a+i,base[i])<<(8*i)for i in range(n))
    def api(self,target):raise AssertionError(('unmapped external',hex(target)))
    def props(self,addr,count):return [(self.load(addr+i*16,4),signed(self.load(addr+i*16+8,8),64))for i in range(count)]
def defaults(m,channel=0,region=0,alpha=0,direction=0,scroll=0,speed=0):
    for a,v in ((0x1bee10,region),(0x1b8d2c,ROOT_WIDGET),(0x10bb398+channel*4,IMAGE),(0x10bb3a0+channel*4,alpha),(0x10bb3a8+channel*4,scroll),(0x10bb3b0+channel*4,direction),(0x10bb3b8+channel*4,speed),(0x10bb3c0+channel*4,640),(0x10bb3c8+channel*4,512 if region else 448)):m.store(a,4,v)
def construct_tests():
    p,a=program((0x10dbe0,0x10e200));cases=steps=0;initial=[]
    for index,region,channel,alpha,direction in itertools.product(range(9),(0,1),(0,1),(0,1),(0,1,2,3)):
        m=Machine(p,a);defaults(m,channel,region,alpha,direction);calls=[]
        def api(t):
            if t==0x15d9e4:
                assert m.r[4]==ROOT_WIDGET and m.string(m.r[5])=='bg';assert m.r[7]==16
                props=m.props(m.r[6],16);colors=bytes(m.load(props[-1][1]+i,1)for i in range(16));calls.append((t,props,colors));m.r[2]=OBJ
            elif t==0x14b1a8:assert m.r[4]==OBJ;calls.append((t,))
            else:raise AssertionError(hex(t))
        m.api=api;result,n=m.invoke(0x10dbe0,index,IMAGE,channel);assert result==OBJ and m.r[29]==0x20000
        height=512 if region else 448;strip=height//8
        x=(index if direction==1 else 7-index)*80 if direction&1 else 0
        y=-1 if direction&1 else(index if direction==0 else 7-index)*strip
        expected=[(0xbd,int(direction>=2)),(0xbc,int(direction>=2)),(0xb8,direction%2),(8,x),(10,y),(0xd,80 if direction&1 else 640),(0xf,height if direction&1 else strip),(0x8b,640),(0x8f,strip),(0x93,640*8000//height),(0x97,0),(0x9b,IMAGE+(index if index<8 else 0)*640*strip*4),(0xa4,0),(0x14,0),(0x11,0)]
        assert calls[0][1][:-1]==expected,(index,direction,calls[0][1],expected)
        assert calls[0][2]==bytes([128 if alpha else 64]*3+[128])*4 and [c[0]for c in calls]==[0x15d9e4,0x14b1a8]
        if(region,channel,alpha,direction)==(0,0,0,0):initial.append(dict(index=index,properties=expected,rgba_hex=calls[0][2].hex()))
        cases+=1;steps+=n
    return cases,steps,initial
def update_tests():
    p,a=program((0x10e920,0x10ece0));cases=steps=0;trace=[]
    for region,channel,toggle,speed in itertools.product((0,1),(0,1),(0,1),(0,1)):
        m=Machine(p,a);defaults(m,channel,region,speed=speed);m.store(0x1b8d60,4,toggle);height=512 if region else 448
        positions={OBJ+i*16:(0,i*height*2)for i in range(8)}
        for i,obj in enumerate(positions):m.store(0x1b8d68+channel*32+i*4,4,obj)
        m.store(0x1b8da8+channel*4,4,OBJ+256);calls=[]
        def api(t):
            if t==0x14cc14:
                x,y=positions[m.r[4]];m.store(m.r[5],4,x);m.store(m.r[6],4,y)
            elif t==0x14c93c:calls.append((m.r[4],m.props(m.r[5],m.r[6])))
            else:raise AssertionError(hex(t))
        m.api=api;_,n=m.invoke(0x10e920,channel);enabled=(1-toggle if channel==0 else toggle)!=0 or speed!=0
        expected=[]
        if enabled:
            for obj,(x,y)in positions.items():expected +=[(obj,[(9,x),(11,y)]),(OBJ+256,[(9,640*16),(11,height*16),(0x9b,IMAGE+7*height//8*640*4)])]
        assert calls==expected and m.load(0x1b8d60,4)==(1-toggle if channel==0 else toggle)
        if(region,channel,toggle,speed)==(0,0,0,0):trace=calls
        cases+=1;steps+=n
    return cases,steps,trace
def setup_bitmap(m,width=640,height=56,bank=0,opacity=255):
    for off,v in ((0xe78,width),(0xe7c,height),(0xe80,width*1000//height),(0xe84,0),(0xe74,4),(0xe90,IMAGE),(0x4ec,bank),(0x618,opacity),(0xea4,0),(0xe88,0),(0xe8c,0),(0xe9c,0),(0xea0,0),(0xe98,0),(0x5d4,0),(0x5a0,0),(0x5a4,0),(0x5ac,width*16),(0x5b0,height*16),(0x4dc,0),(0x4e0,0)):m.store(OBJ+off,4,v)
def packet_tests():
    p,a=program((0x15e1bc,0x15e2cc),(0x15e3ec,0x15e7cc),(0x16fbf4,0x16fc98),(0x1701c8,0x170370),(0x170518,0x1705dc))
    cases=steps=0;packets=[]
    for entry,height in itertools.product((0x15e1bc,0x15e3ec),(56,64)):
        m=Machine(p,a);setup_bitmap(m,height=height);calls=[]
        def api(t):
            assert t==0x170370,hex(t)
            reg=m.r[4]&0x7f;assert reg in m.regs;m.r[2]=m.regs[reg]['address'];calls.append(reg)
        m.api=api;_,n=m.invoke(entry,OBJ);steps+=n;cases+=1
        address=OBJ+(0x930 if entry==0x15e1bc else 0xbb0);count=5 if entry==0x15e1bc else 20
        rows=[(m.load(address+i*16+8,8),m.load(address+i*16,8))for i in range(count)]
        if entry==0x15e1bc:
            expected=[(0x3f,0),(0x50,(0x3000<<32)|(10<<48)),(0x52,640|(height<<32)),(0x51,0),(0x53,0)]
            assert (m.load(OBJ+0x920,8),m.load(OBJ+0x928,8))==(0x1000000000008005,14)
            assert(m.load(OBJ+0x980,8),m.load(OBJ+0x988,8))==(0x0800000000008000|(640*height*4//16),0)
        else:
            # Independent bit positions from the GS register layout. Full
            # original varargs/packing executes, including caller stack pairs.
            cbp=0x3000+10*((height+63)//64)*16
            tex0=0x3000|(10<<14)|(10<<26)|(6<<30)|(1<<34)|(cbp<<37)|(1<<61)
            expected=[(0x3f,0),(0x86,tex0),(0x94,(16<<32)|0x61),(0xc7,13),(0x88,5|(255<<14)|(255<<34)),(0xc2,(128<<32)|0x44),(0x49,0),(0,0x15c)]+[(r,0)for _ in range(4)for r in(1,3,5)]
            assert(m.load(OBJ+0xba0,8),m.load(OBJ+0xba8,8))==(0x1000000000008014,14)
        assert rows==expected,(entry,height,rows,expected)
        packets.append(dict(entry=hex(entry),height=height,pairs=[[hex(r),hex(v)]for r,v in rows],lookups=calls))
    return cases,steps,packets
def color_tests():
    p,a=program((0x15e7cc,0x15e870));cases=steps=0
    for bank,opacity,alpha in itertools.product((0,1),range(256),(0,128,255)):
        m=Machine(p,a);setup_bitmap(m,bank=bank,opacity=opacity)
        supplied=bytes(v for i in range(4)for v in (64+i,128+i,255-i,alpha))
        for i,v in enumerate(supplied):m.store(OBJ+0x5c0+i,1,v)
        _,n=m.invoke(0x15e7cc,OBJ);steps+=n;cases+=1
        got=bytes(m.load(OBJ+bank*0x170+0xc30+i*0x30+j,1)for i in range(4)for j in range(4))
        assert got==bytes(v if i%4!=3 else v*opacity//255 for i,v in enumerate(supplied))
        assert all(m.load(OBJ+(1-bank)*0x170+0xc30+i*0x30,4)==0 for i in range(4))
    return cases,steps
def geometry_tests():
    p,a=program((0x15e884,0x15ec5c));cases=steps=0;initial=[]
    for bank,region,index,fx,fy in itertools.product((0,1),(0,1),range(9),(0,1),(0,1)):
        h=64 if region else 56;m=Machine(p,a);setup_bitmap(m,height=h,bank=bank)
        m.store(OBJ+0x5a4,4,index*h*16);m.store(OBJ+0xe88,4,fx);m.store(OBJ+0xe8c,4,fy)
        _,n=m.invoke(0x15e884,OBJ);steps+=n;cases+=1
        verts=[(m.load(OBJ+bank*0x170+0xc50+i*0x30,2),m.load(OBJ+bank*0x170+0xc52+i*0x30,2))for i in range(4)]
        expected=[(0,index*h*16),(0,(index+1)*h*16),(640*16,index*h*16),(640*16,(index+1)*h*16)]
        assert verts==expected,(index,verts,expected)
        uv=[(m.load(OBJ+bank*0x170+0xc40+i*0x30,2)&0x3fff,m.load(OBJ+bank*0x170+0xc42+i*0x30,2)&0x3fff)for i in range(4)]
        u0,u1=(640*16-8,0)if fx else(0,640*16);v0,v1=(h*16-8,0)if fy else(0,h*16)
        assert uv==[(u0,v0),(u0,v1),(u1,v0),(u1,v1)]
        if(bank,region,fx,fy)==(0,0,0,0):initial.append(dict(index=index,xyz_xy_12_4=verts,uv_12_4=uv))
    return cases,steps,initial
def draw_order_tests():
    p,a=program((0x15dac4,0x15dbbc),(0x14d678,0x14d6f0));cases=steps=0
    for bank,count,flags,fmt in itertools.product((0,1),(0,1,2),(0,1,2,31),(0,0x13)):
        m=Machine(p,a);setup_bitmap(m,bank=bank);m.store(OBJ+0xea8,4,count);m.store(OBJ+0xeb0,8,flags);m.store(OBJ+0xe84,4,fmt);m.store(0x1c4280,4,0x14d678);calls=[]
        def api(t):
            t&=0xffffffff;assert t in(0x15e030,0x15e110,0x15eaf4,0x171828),hex(t)
            calls.append((t,m.r[4]))
        m.api=api;_,n=m.invoke(0x15dac4,OBJ);cases+=1;steps+=n
        expected=[]
        if count and flags&30:expected +=[(0x15e030,OBJ),(0x15e110,OBJ)]
        if count and flags&1:expected +=[(0x15eaf4,OBJ)]
        expected +=[(0x171828,OBJ+bank*0xa0+0x910)]
        if fmt==0x13:expected +=[(0x171828,OBJ+bank*0xa0+0xa50)]
        expected +=[(0x171828,OBJ+bank*0x170+0xb90)]
        assert calls==expected,(calls,expected)
        assert m.load(OBJ+0x4ec,4)==(bank^1)
        assert m.load(OBJ+0xea8,4)==max(count-1,0)and m.load(OBJ+0xeb0,8)==(flags if count else 0)
    return cases,steps
def property_tests():
    p,a=program((0x14c5c0,0x14c614),(0x1523d0,0x15243c),(0x1524a4,0x152568),(0x152580,0x15259c));m=Machine(p,a)
    # Run actual class default iteration and the two relevant original scalar
    # accessors. Other original property callbacks are observed only.
    def api(t):
        if t==0x19f108:
            key=m.load(m.r[4],4);assert(m.r[5],m.r[6],m.r[7],m.r[8])==(0x1c2550,43,20,0x152668)
            matches=[0x1c2550+i*20 for i in range(43)if m.load(0x1c2550+i*20,4)==key];assert len(matches)==1;m.r[2]=matches[0]
        else:assert 0x152500<=t<=0x152670,hex(t)
    # Class initialization sorts property descriptors by key. Materialize that
    # explicit fixture from the pinned table; the sort itself is an observed
    # library boundary, not a claimed original qsort execution.
    rows=sorted((bytes(m.load(0x1c2550+i*20+j,1)for j in range(20))for i in range(43)),key=lambda row:int.from_bytes(row[:4],'little'))
    for i,row in enumerate(rows):
        for j,v in enumerate(row):m.store(0x1c2550+i*20+j,1,v)
    m.api=api;_,steps=m.invoke(0x14c5c0,0x1c28b0,OBJ)
    # The paired integer/fixed-point properties share storage. In the raw
    # table, the later direct setter wins:32 units, not32 pixels.
    assert m.load(OBJ+0x5d4,4)==32 and m.load(OBJ+0x618,4)==255
    wanted=[(0x152580,OBJ+0x5d4,0x502e5c),(0x152590,OBJ+0x5d4,0x502e5c),(0x15255c,OBJ+0x618,0x502e84)]
    got=[c for c in m.calltrace if c[1]in(OBJ+0x5d4,OBJ+0x618)];assert got==wanted,got
    m.store(0x30000,4,0x14);m.store(0x30008,8,0);_,n=m.invoke(0x14c5e4,0x1c28b0,OBJ,0x30000,1);steps+=n
    assert m.load(OBJ+0x5d4,4)==0 and m.load(OBJ+0x618,4)==255
    return 2,steps
def inheritance_tests():
    p,a=program((0x14b2a0,0x14b32c),(0x14c2f0,0x14c3b8),(0x14d328,0x14d344),(0x156454,0x156478),(0x15da18,0x15da3c));m=Machine(p,a);sorts=[]
    def api(t):
        if t==0x14d314:return # Core global initialization is an observed boundary.
        assert t==0x1523b0,hex(t);table,count=m.r[4],m.r[5];sorts.append((table,count))
        rows=sorted((bytes(m.load(table+i*20+j,1)for j in range(20))for i in range(count)),key=lambda row:int.from_bytes(row[:4],'little'))
        for i,row in enumerate(rows):
            for j,v in enumerate(row):m.store(table+i*20+j,1,v)
    m.api=api;_,steps=m.invoke(0x14c2f0,0x1c59f0)
    assert m.load(0x1c4280,4)==0x14d678 and m.load(0x1c5a68,4)==0x14d678
    assert all(m.load(cls+0x50,4)==1 for cls in(0x1c28b0,0x1c4208,0x1c59f0))
    assert sorts==[(0x1c2550,43),(m.load(0x1c4208+0x64,4),m.load(0x1c4208+0x68,4)),(0x1c58c0,15)]
    return 1,steps
def interpreter_checks():
    cases=0
    for op,value in itertools.product((6,7,0x16,0x17),(-1,0,1)):
        p={0x100:(op<<26)|(4<<21)|2,0x104:0x24420001,0x108:0x24420002,0x10c:0x03e00008,0x110:0}
        m=Machine(p,{});result,_=m.invoke(0x100,value);take=value<=0 if op in(6,0x16)else value>0
        assert result==(1 if take else 2 if op in(0x16,0x17)else 3);cases+=1
    # JALR must read its target before the delay-slot register replacement,
    # establish a return PC, execute the delay, then resume original code.
    p={0x100:0x27bdfff0,0x104:0xffbf0000,0x108:0x0080f809,0x10c:0x24040007,0x110:0xdfbf0000,0x114:0x03e00008,0x118:0x27bd0010}
    m=Machine(p,{});seen=[];m.api=lambda t:seen.append((t,m.r[4],m.r[31]));m.invoke(0x100,0x60000)
    assert seen==[(0x60000,7,0x110)]and m.r[29]==0x20000;cases+=1
    p={0x100:(2<<26)|(0x60000>>2),0x104:0x24040009};m=Machine(p,{});seen=[];m.api=lambda t:seen.append((t,m.r[4]));m.invoke(0x100)
    assert seen==[(0x60000,9)];cases+=1
    return cases
def main():
    checks=interpreter_checks();cc,cs,initial=construct_tests();uc,us,updates=update_tests();pc,ps,packets=packet_tests();colc,cols=color_tests();gc,gs,geometry=geometry_tests();dc,ds=draw_order_tests();prc,prs=property_tests();ic,ins=inheritance_tests()
    paths=[Path(__file__),HERE/'source_tools.py',HERE/'source_evidence.json',HERE/'source_words.json',HERE.parent/'font_render_contract/test_context.py',HERE.parent/'font_geometry/original.py',HERE.parent/'font_recovery/test_upload.py',HERE.parent/'font_recovery/test_font.py',HERE.parents[1]/'battle_music/test_waveform_contract.py',HERE.parents[1]/'battle_music/test_controller.py',ROOT/'native_prototype/frontend_iteration6/tests/test_timer_contract.py']
    report=dict(status='passed',constructor_cases=cc,no_scroll_update_cases=uc,packet_cases=pc,color_cases=colc,geometry_uv_cases=gc,draw_order_cases=dc,property_cases=prc,inheritance_cases=ic,interpreter_checks=checks,original_instructions=cs+us+ps+cols+gs+ds+prs+ins,initial_properties=initial,initial_update_trace=updates,packets=packets,initial_geometry=geometry,inputs={str(p.relative_to(ROOT)):sha(p.read_bytes())for p in paths},mismatches=0,
        limits='Original instructions with observed widget creation/property APIs and GS metadata lookup supplied; original class inheritance and bank-switch callback execute. Core global initialization, descriptor sort, and other default-property setters are observed boundaries; opacity default255 and explicit bias0 execute. No allocation, IO, actual DMA engine, GPU rasterization, dynamic parent opacity inheritance or screen parity.')
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if not isinstance(v,list)},indent=2))
if __name__=='__main__':main()
