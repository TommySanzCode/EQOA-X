"""Independent bounded model of original three-record font cache and budgets.

This model does not execute or consult the instruction oracle. Glyph lookup
uses the separately recovered original PF tables. No rendering backend is
claimed: emitted actions denote original packet writes, not completed GPU work.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'font_recovery'))
from font_model import Font,next_utf8
def rewind_utf8(raw,cursor):
 if not cursor:return -1,0
 while cursor:
  cursor-=1;b=raw[cursor]
  if b<128 or 0xc0<=b<0xf8:break
 return 0,cursor
class Cache:
 def __init__(self,font):
  self.font=Font(font);self.rows=[dict(code=0,uploaded=0,slot=-1,face=0,bitmap=0,metrics=0)for _ in range(3)]
  self.order=[0,1,2];self.layout=[0]*8;self.face=0;self.material=0;self.actions=[];self.used=0;self.cursor=0
 def choose(self,code):
  selected=self.order[0];candidate=None;index=0
  if self.rows[selected]['code']!=code:
   for i,k in enumerate(self.order):
    selected=k;index=i;r=self.rows[k]
    if r['code']==code:break
    if r['slot']!=-1:candidate=k
    if r['code']==0:break
  r=self.rows[selected]
  if index:
   self.order.pop(index);self.order.insert(0,selected)
   if r['slot']==-1 and candidate is not None and candidate!=selected:
    r['slot']=self.rows[candidate]['slot'];r['uploaded']=0
    self.rows[candidate]['slot']=-1;self.rows[candidate]['uploaded']=0
  if r['code']!=code:
   r['code']=code;r['uploaded']=0;g=self.font.lookup(code)
   if g:r.update(face=g.face,bitmap=g.bitmap,metrics=g.metrics_offset)
   else:r['face']=0
  return selected,r
 def glyph(self,code,capacity):
  selected,r=self.choose(code)
  if not r['face']:return -2
  g=self.font.lookup(code);assert g and g.face==r['face'] and g.bpp==4
  if not r['uploaded']:
   if g.face!=self.face:
    cw,ch=(g.width+9)&~7,(g.height+5)&~3
    if self.layout[:3]!=[20,cw,ch]:
     self.layout=[20,cw,ch,(128//cw)*(128//ch),128,128,7,7]
     for slot,k in enumerate(self.order):self.rows[k]['uploaded']=0;self.rows[k]['slot']=slot if slot<self.layout[3]else -1
     self.material=1
    if capacity-self.used<8:return -1
    self.material=1;self.used+=8;self.actions.append(('palette',code,selected,8));self.face=g.face
   cw,ch=self.layout[1:3];qwords=(cw*ch*4+127)//128+9
   if capacity-self.used<qwords:return -1
   self.used+=qwords;self.actions.append(('upload',code,selected,qwords));r['uploaded']=1
  if self.material:
   if capacity-self.used<4:return -1
   self.used+=4;self.actions.append(('material',code,selected,4));self.material=0
  if capacity-self.used<40:return -1
  self.used+=40;self.actions.append(('geometry',code,selected,40));return 0
 def stream(self,raw,capacity=4096,resume=False,prefix=0):
  self.actions=[];self.used=prefix
  if not resume:self.cursor=0;self.material=1
  result=-1
  while True:
   code,new=next_utf8(raw,self.cursor);self.cursor=new
   if code<=0:return 0
   if code in(0xfeff,0xfffe,0xffff):continue
   if code<32:raise ValueError('Formatting controls are outside the ordinary stream contract')
   status=self.glyph(code,capacity)
   if status==-2:status=self.glyph(0xd818,capacity)
   if status==-1:self.cursor=rewind_utf8(raw,self.cursor)[1];return result
   result=1
 def normalized(self):
  return [dict(record=k,**self.rows[k])for k in self.order]
