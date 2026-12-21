"""Independent integer expectations, explicitly preserving wrapped source math."""
def word(n):return n&0xffffffff
def signed(n):return (n&0x7fffffff)-(n&0x80000000)
def add(*v):return signed(sum(v))
def derive(g,incoming,clip):
 x,y,w,h,bias=g;tx=add(incoming[0],x,bias);ty=add(incoming[1],y,bias)
 own=[tx,ty,add(tx,w),add(ty,h)]
 a,b,c,d=clip
 if c<a:a,c=c,a
 if d<b:b,d=d,b
 if own[2]<own[0]:own[0],own[2]=own[2],own[0]
 if own[3]<own[1]:own[1],own[3]=own[3],own[1]
 own=[max(a,own[0]),max(b,own[1]),min(c,own[2]),min(d,own[3])]
 return(tx,ty,*own,int(own[0]<own[2]and own[1]<own[3]))
def packet(derived,width,height,field,old):
 tx,ty,l,t,r,b,valid=derived
 ox=word(32768-(width>>1)*16-tx)&65535
 oy=word(32768-(height>>1)*16-ty)&65535
 initial=old&0xf800f800f800f800
 if valid:initial|=(l>>4&2047)|(((r>>4)-1)&2047)<<16|((add(t,7)>>4)&2047)<<32|(((add(b,15)>>4)-1)&2047)<<48
 active_y=(oy+(8 if field else 0))&65535
 active=initial&0xf800f800ffffffff
 active|=(add(t,field*8)>>4&2047)<<32|(((add(b,field*8,7)>>4)-1)&2047)<<48
 return ox,oy,initial,active_y,active
