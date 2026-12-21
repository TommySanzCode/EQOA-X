"""Original PF glyph-to-texture upload payload; no GS rasterizer or VU geometry."""
import json,struct
from test_font import Original,Font,HERE,SOURCE,FONT,RENDERER,program,MASK,signed,sha
PACKET=0x33000;RECORD=0x34000;BUFFER=0x40000
class Upload(Original):
    def run(self):
        pc=self.base
        while pc in self.words:
            assert self.steps<30000,hex(pc)
            w=self.words[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31
            if op in(4,5,0x14,0x15):
                self.steps+=1;take=(self.r[rs]==self.r[rt])==(op in(4,0x14))
                if take or op not in(0x14,0x15):self.plain(self.words[pc+4])
                pc=pc+4+signed(w&65535,16)*4 if take else pc+8
            elif op in(2,3):
                self.steps+=1;target=((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)
                if op==3:self.r[31]=pc+8
                self.plain(self.words[pc+4])
                if target in self.words:pc=target
                else:self.api(target);pc+=8
            elif op==0 and(w&63)==8:
                self.steps+=1;target=self.r[rs];self.plain(self.words[pc+4]);pc=target
            else:self.plain(w);pc+=4
        return pc
    def plain(self,w):
        op,rs,rt,rd,sa,fn=w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31,(w>>6)&31,w&63
        if op==0 and fn in(0x1a,0x1b):
            self.steps+=1
            a,b=(signed(self.r[rs],32),signed(self.r[rt],32))if fn==0x1a else(self.r[rs]&0xffffffff,self.r[rt]&0xffffffff)
            assert b!=0
            q=abs(a)//abs(b)*(-1 if(a<0)!=(b<0)else 1);r=a-q*b;self.lo=signed(q,32)&MASK;self.hi=signed(r,32)&MASK
        elif op==0 and fn in(0x3a,0x3e,0x3f,0x14,0x16):
            self.steps+=1
            if fn==0x14:v=self.r[rt]<<(self.r[rs]&63)
            elif fn==0x16:v=self.r[rt]>>(self.r[rs]&63)
            elif fn==0x3f:v=signed(self.r[rt],64)>>(sa+32)
            else:v=self.r[rt]>>(sa+(32 if fn==0x3e else 0))
            self.r[rd]=v&MASK
        elif op==0x1c and fn==0x18:
            self.steps+=1;self.r[rd]=signed(signed(self.r[rs],32)*signed(self.r[rt],32),32)&MASK
        elif op==0xe:self.steps+=1;self.r[rt]=self.r[rs]^(w&65535)
        else:super().plain(w)
        self.r[0]=0
def expected(font,g):
    # Source0x18ac18 format0 table masks7/3; upload adds one zero border
    # row/column, pads remaining columns, and places the next row immediately.
    width=(g.width+7+2)&~7;height=(g.height+3+2)&~3
    pixels=bytearray(width*height);raw=font.pixels4(g)
    for y in range(g.height):pixels[(y+1)*width+1:(y+1)*width+1+g.width]=raw[y*g.width:(y+1)*g.width]
    packed=bytes(pixels[i]|(pixels[i+1]<<4)for i in range(0,len(pixels),2))
    return width,height,packed
def execute(program,raw,g,capacity,slot):
    m=Upload(program,raw);width,height,payload=expected(Font(raw),g)
    for off,value in[(0x370,FONT+g.face),(0x388,PACKET),(0x384,capacity),(0x354,0x8c100)]:m.store(RENDERER+off,4,value)
    for off,value in[(0x35c,20),(0x35e,width),(0x360,height),(0x364,128)]:m.store(RENDERER+off,2,value)
    for i,v in enumerate((BUFFER,BUFFER,0,0,0,0)):m.store(PACKET+4*i,4,v)
    m.store(RECORD+8,4,slot);m.store(RECORD+0x10,4,FONT+g.face);m.store(RECORD+0x14,4,FONT+g.bitmap)
    result,steps=m.invoke(0x18b000,RENDERER,RECORD)
    end=m.load(PACKET,4);packet=bytes(m.load(BUFFER+i,1)for i in range(end-BUFFER))
    if not result:assert not packet
    else:
        n=(len(payload)+15)//16;tag=struct.pack('<QQ',0x0800000000000000+n,0);offset=packet.find(tag)
        assert offset>=0 and offset%16==0
        assert packet[offset+16:offset+16+len(payload)]==payload,(hex(g.face),g.index,offset)
        # Destination position follows original cache-slot / cells-per-row.
        cells=128//width;position=(slot%cells*width)<<32|(slot//cells*height)<<48
        assert struct.pack('<QQ',position,0x51)in packet
    return steps,result,len(packet)
def main():
    p=program();rawcode=(SOURCE/'0018b000.bin').read_bytes();evidence=json.loads((HERE/'source_evidence.json').read_text());assert sha(rawcode)==next(r['sha256']for r in evidence['functions']if r['address']==0x18b000)
    p.update(zip(range(0x18b000,0x18b000+len(rawcode),4),struct.unpack('<%dI'%(len(rawcode)//4),rawcode)))
    cases=steps=bytes_compared=0
    for name in('JAPANESE.PF','EUROPEAN.PF'):
        raw=(HERE/'assets'/name).read_bytes();font=Font(raw)
        for code in list(range(32,127))+[0xa1,0x3042,0x65e5,0xd818]:
            g=font.lookup(code)
            if not g:continue
            width,height,payload=expected(font,g);required=(len(payload)+15)//16+9
            for capacity,slot in[(required-1,0),(required,0),(512,1),(512,5)]:
                count,result,n=execute(p,raw,g,capacity,slot);assert result==int(capacity>=required)
                cases+=1;steps+=count;bytes_compared+=len(payload)if result else 0
    report=dict(status='passed',cases=cases,instructions=steps,texture_payload_bytes=bytes_compared,mismatches=0,
        inputs={x.name:sha(x.read_bytes())for x in [HERE/'test_upload.py',HERE/'test_font.py',HERE/'font_model.py',HERE/'source_evidence.json']},
        limits='Original glyph upload and packet-capacity behavior for actual 4bpp faces; layout fields supplied from recovered format0 table. No VU glyph geometry, GS texture filtering or composited screen parity.')
    (HERE/'host/upload_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
