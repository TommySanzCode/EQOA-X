"""Recover actual English notice rows from original TextBox control words.

TextWidth uses the already recovered original ArialUI glyph advances. Font
measurement and bounded substring copying are controlled service fixtures;
the complete original wrapping and centering control flow executes.
"""
from pathlib import Path
import hashlib,json,struct
from test_window_model import WindowMachine
from test_notice import M32,M64,signed
from pin_source import ROOT,HERE
class TextMachine(WindowMachine):
    def __init__(self):
        super().__init__((320,246,400,5,21,0,'IT'));self.draws=[];self.count_steps=0
        for a in(0x8c5770,0x8c5ec0,0x8c5ee8):
            b=(HERE/'source'/f'{a:08x}.analysis.bin').read_bytes();self.code.update(zip(range(a,a+len(b),4),struct.unpack('<%dI'%(len(b)//4),b)))
        metrics=json.loads((ROOT/'native_prototype/front_end_fidelity/assets/arialui/arialui_fidelity_metrics.json').read_text())
        self.advance={g['code_unit']:g['draw_advance']for g in metrics['glyphs']}
        assert metrics['source_glyph_height']==21
        self.words=json.loads((HERE/'source_evidence.json').read_text())['original_words']
        for address,text in [(0x570000,self.words['0x30f']),(0x580000,'|q'+self.words['0x312']+'|w')]:
            for i,c in enumerate(text):self.write(address+i*2,ord(c),2)
            self.write(address+len(text)*2,0,2)
        self.call(0x8c4c00,[self.window,0x700000,0x540000,0x540010,400,5,0]);self.call(0x8c4e78,[self.window,0x550000])
    def chars(self,a):return bytes.fromhex(self.text(a)).decode('utf-16-be')
    def instruction(self,pc,delay=False):
        w=self.code[pc]
        if w>>26==13:
            self.steps+=1;self.visited.add(pc);self.r[(w>>16)&31]=self.r[(w>>21)&31]|(w&65535);self.r[0]=0;return pc+4
        if w>>26==0 and w&63==39:
            self.steps+=1;self.visited.add(pc);self.r[(w>>11)&31]=~(self.r[(w>>21)&31]|self.r[(w>>16)&31])&M64;self.r[0]=0;return pc+4
        if w>>26==0 and w&63 in(36,38):
            self.steps+=1;self.visited.add(pc);a,b=self.r[(w>>21)&31],self.r[(w>>16)&31];self.r[(w>>11)&31]=(a&b if w&63==36 else a^b)&M64;self.r[0]=0;return pc+4
        return super().instruction(pc,delay)
    def width(self,text):
        width=0;i=0
        while i<len(text):
            if text[i]=='|':
                if i+1==len(text):break
                assert text[i+1]in'qw';width+=16;i+=2
            else:width+=self.advance[ord(text[i])];i+=1
        return width
    def external(self,a):
        p,q,u,v,t0,t1,t2=[x&M32 for x in self.r[4:11]]
        if a==0x8094c8:
            assert q==0x200 and v<=255
            i=0
            while i<v and self.read(u+i*2,2):self.write(p+i*2,self.read(u+i*2,2),2);i+=1
            self.write(p+i*2,0,2);self.r[2]=p
        elif a==0x8c6f30:assert p==self.window;self.r[2]=self.width(self.chars(q))
        elif a==0x8c7040:
            assert p==self.window and t0==self.window+0x130 and t1==8
            self.draws.append(dict(text=self.chars(q),x=signed(u,32),row_center_y=signed(v,32)))
        else:super().external(a)
def main():
    m=TextMachine();m.call(0x8c5ee8,[m.window,0x570000,320]);lines=signed(m.r[2],32);assert lines==2
    m.call(0x8c5ec0,[m.window,0x570000,40,1,320,lines+1,0,8]);body=list(m.draws)
    m.call(0x8c5ec0,[m.window,0x580000,0,4,400,1,0,8]);footer=m.draws[-1]
    assert [d['text']for d in body]==['No "Your Network Configuration" ','file found.']
    assert [d['row_center_y']for d in body]==[226,243]and footer['row_center_y']==277
    paths=[Path(__file__),HERE/'test_window_model.py',HERE/'test_notice.py',HERE/'source_evidence.json',HERE/'layout_source_evidence.json',ROOT/'native_prototype/front_end_fidelity/assets/arialui/arialui_fidelity_metrics.json']
    report=dict(status='passed',body_lines=lines,window_rows=lines+3,window_outer=[120,180,400,133],window_inner=[130,190,381,113],body=body,footer=footer,
        title_width=m.width(m.words['0x2ff']),original_instructions=m.total,source_pins={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},
        scope='Original CountLines/TextBox/RowCenter executed with recovered ArialUI advances and substring fixtures; draw calls observed, no renderer/PS2 execution.')
    (HERE/'tests'/'english_measure.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
