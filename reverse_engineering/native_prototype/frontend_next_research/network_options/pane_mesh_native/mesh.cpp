#include "mesh.hpp"
#include "sample_math.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_pane_mesh {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-reinterpret_cast<std::uintptr_t>(p);}
bool owned(State&s,const Resources&r,Object o){
 if(!o.id||o.id>=0x80000000u||o.bytes<0x5f00||o.bytes>1048576||o.bytes>0x80000000u-o.id||r.words>16385)return false;
 const void*p[]={&s,&r,o.data,r.angle_table};const std::size_t n[]={sizeof s,sizeof r,o.bytes,r.words*4};
 for(unsigned i=0;i<4;++i){if(i==3&&!n[i]){if(p[i])return false;continue;}if(!span(p[i],n[i]))return false;for(unsigned j=0;j<i;++j)if(n[j]&&overlap(p[i],n[i],p[j],n[j]))return false;}return true;
}
struct Point{std::int32_t x,y;};
std::int32_t integer(Word v){std::int32_t i;std::memcpy(&i,&v,4);return i;}
class Writer {
 State&s;const Resources&r;Object o;Word b=0;std::int32_t w=0,h=0,m[4]{},style=0;
 bool fail(Status status,Word at){if(s.status==Status::Ok){s.status=status;s.failed_at=at;}return false;}
 template<class T>T get(Word at)const{T v;std::memcpy(&v,o.data+at,sizeof v);return v;}
 template<class T>void put(Word at,T v){std::memcpy(o.data+at,&v,sizeof v);}
 void copy(Word to,Word from,std::size_t n){std::memcpy(o.data+to,o.data+from,n);s.copied_bytes+=Word(n);}
 void xy(Word at,std::int32_t x,std::int32_t y){put<std::uint16_t>(at,std::uint16_t(Word(x)+get<Word>(0x4dc)));put<std::uint16_t>(at+2,std::uint16_t(Word(y)+get<Word>(0x4e0)));++s.coordinate_writes;}
 bool sine(std::int32_t a,Word&out){
  if(r.words!=16385)return fail(Status::MissingAngleTable,0x14c6c4);
  const bool negative=a<0;Word u=Word(negative?-std::int64_t(a):a)%65536;bool sign=negative;if(u>32767){u-=32768;sign=!sign;}if(u>16383)u=32768-u;
  out=r.angle_table[u];const Word exp=(out>>23)&255;if((out&0x80000000u)||out>0x3f800000u||(out&&exp<113))return fail(Status::UnsupportedAngleValue,0x14c6c4);if(sign)out^=0x80000000u;return true;
 }
 bool product(std::int32_t radius,std::int32_t angle,bool cosine,std::int32_t&out){
  Word word;if(!sine(angle+(cosine?16384:0),word))return false;out=detail::sample_product(radius,word);return true;
 }
 std::int32_t lerp(std::int32_t a,std::int32_t z,std::int32_t p,std::int32_t extent){return extent?std::int32_t((std::int64_t(z)*p+std::int64_t(a)*(extent-p))/extent):(a+z)/2;}
 std::uint8_t opacity(std::int32_t alpha){return std::uint8_t(integer(get<Word>(0x618)*Word(alpha))/255);}
 void color(Word at,Point p){
  std::uint8_t top[4],bottom[4];for(unsigned k=0;k<4;++k){auto a=lerp(get<std::uint8_t>(0x5c0+k),get<std::uint8_t>(0x5c4+k),p.x,w),z=lerp(get<std::uint8_t>(0x5c8+k),get<std::uint8_t>(0x5cc+k),p.x,w);if(a<0)a=0;if(z<0)z=0;top[k]=k==3?opacity(a):std::uint8_t(a);bottom[k]=k==3?opacity(z):std::uint8_t(z);}
  for(unsigned k=0;k<4;++k)put<std::uint8_t>(at+k,std::uint8_t(lerp(top[k],bottom[k],p.y,h)));++s.color_writes;
 }
 void border(Word at,Word index){for(unsigned k=0;k<3;++k)put<std::uint8_t>(at+k,get<std::uint8_t>(0x5ea0+index*4+k));put<std::uint8_t>(at+3,opacity(get<std::uint8_t>(0x5ea3+index*4)));++s.color_writes;}
 void center_points(Point(&p)[14]){
  const auto cx=m[0]-m[1]+w/2,cy=m[2]-m[3]+h/2,hx=(w-2*(m[0]+m[1]))/2,hy=(h-2*(m[2]+m[3]))/2;
  std::int32_t extra[4];for(unsigned i=0;i<4;++i)extra[i]=get<Word>(0x5ed4+i*4)?0:style/4;const auto xr=cx+hx,xl=cx-hx,yt=cy-hy,yb=cy+hy,ot=yt-m[2]-extra[0],ob=yb+m[3]+extra[1],ol=xl-m[0]-extra[2],orr=xr+m[1]+extra[3];
  const Point v[]={{cx,cy},{xr,ot},{xr,yt},{orr,yt},{orr,yb},{xr,yb},{xr,ob},{xl,ob},{xl,yb},{ol,yb},{ol,yt},{xl,yt},{xl,ot},{xr,ot}};std::memcpy(p,v,sizeof v);
 }
 bool center(bool geometry){Point p[14];center_points(p);const Word at=(geometry?0x990:0x980)+b*0x8c0;const Word x=get<Word>(0x5a0)+get<Word>(0x5d4),y=get<Word>(0x5a4)+get<Word>(0x5d4);for(unsigned i=0;i<14;++i)if(geometry)xy(at+i*32,integer(Word(p[i].x)+x),integer(Word(p[i].y)+y));else color(at+i*32,p[i]);return true;}
 bool inner(bool geometry){
  for(unsigned c=0;c<4;++c){const Word shape=get<Word>(0x5ec0+c*4);if(shape>3)continue;if(geometry&&shape>1)return fail(Status::UnsupportedShape,shape==2?0x16afa0:0x16b1dc);
   const int sx=c&1?1:-1,sy=c&2?1:-1;const auto rx=m[c&1],ry=m[2+(c>>1)],cx=(c&1)?w-2*rx:2*rx,cy=(c&2)?h-2*ry:2*ry;const Word at=(geometry?0xb70:0xb60)+c*0x1a0+b*0x8c0;
   const Word tx=geometry?get<Word>(0x5a0)+get<Word>(0x5d4):0,ty=geometry?get<Word>(0x5a4)+get<Word>(0x5d4):0;
   auto emit=[&](unsigned i,Point p){if(geometry)xy(at+i*32,integer(Word(p.x)+tx),integer(Word(p.y)+ty));else color(at+i*32,p);};
   if(shape<=1){emit(0,{cx,cy});const unsigned duplicates=shape?3:8;for(unsigned i=1;i<=duplicates;++i)copy(at+i*32,at+(i-1)*32,8);
    if(!shape){emit(9,{cx,cy+sy*ry});emit(10,{cx+sx*rx,cy+sy*ry});emit(11,{cx+sx*rx,cy});}
    else {const int start=c==0?32768:c==1?-16384:c==2?16384:0;for(unsigned i=0;i<8;++i){std::int32_t x,y;const int angle=start+int(i*16384/7);if(!product(rx,angle,true,x)||!product(ry,angle,false,y))return false;emit(i+4,{cx+x,cy+y});}}
   }else{
    const bool vertical=shape==2;const Word flag=vertical?(c<2?0x5ed4:0x5ed8):(c&1?0x5ee0:0x5edc);const int extra=get<Word>(flag)?0:style/4;
    if(vertical){emit(0,{cx+sx*rx,cy+sy*(ry+extra)});emit(1,{cx,cy+sy*(ry+extra)});}else{emit(0,{cx+sx*(rx+extra),cy+sy*ry});emit(1,{cx+sx*(rx+extra),cy});}emit(2,{cx,cy});
    for(unsigned i=0;i<8;++i){std::int32_t x,y;const int angle=int(i*16384/7)+(vertical?0:-16384);if(!product(rx,angle,true,x)||!product(ry,angle,false,y))return false;emit(3+i,vertical?Point{cx+2*sx*rx-sx*x,cy+sy*y}:Point{cx+sx*x,cy+2*sy*ry+sy*y});}
    emit(11,vertical?Point{cx+2*sx*rx,cy+sy*(ry+extra)}:Point{cx+sx*(rx+extra),cy+2*sy*ry});
   }
  }return true;
 }
 bool flat_outer(){for(unsigned i=0;i<18;++i)for(unsigned band=0;band<3;++band){const Word at=0x1ac0+b*0x740+band*0x260+i*32;border(at,band+i%2);for(unsigned c=3;c;--c)copy(at+c*0xe80,at,8);}return true;}
 bool flat_edges(){for(unsigned i=0;i<8;++i){const Word at=0x54c0+b*0x140+i*32;border(at,i/2);for(unsigned c=3;c;--c)copy(at+c*0x280,at,8);}return true;}
 bool outer(){
  const int q=style/4,half=style/2,last=style-q;const Word tx=get<Word>(0x5a0)+get<Word>(0x5d4),ty=get<Word>(0x5a4)+get<Word>(0x5d4);
  for(unsigned c=0;c<4;++c){const Word shape=get<Word>(0x5ec0+c*4);if(shape>3)continue;if(shape>1)return fail(Status::UnsupportedShape,shape==2?0x16c0a8:0x16c4d8);
   const int sx=c&1?1:-1,sy=c&2?1:-1;const auto rx=m[c&1],ry=m[2+(c>>1)],cx=(c&1)?w-2*rx:2*rx,cy=(c&2)?h-2*ry:2*ry;const Word base=0x1ac0+c*0xe80+b*0x740;
   auto emit=[&](unsigned band,unsigned i,int x,int y){xy(base+band*0x260+i*32+16,integer(Word(x)+tx),integer(Word(y)+ty));};
   if(shape==1){const int start=c==0?32768:c==1?-16384:c==2?16384:0;for(unsigned i=0;i<8;++i){const int angle=start+int(i*16384/7);const int offsets[]={-q,0,half,last};for(unsigned band=0;band<3;++band){if(band)copy(base+band*0x260+i*64,base+(band-1)*0x260+i*64+32,32);else{std::int32_t x,y;if(!product(rx+offsets[0],angle,true,x)||!product(ry+offsets[0],angle,false,y))return false;emit(0,i*2,cx+x,cy+y);}std::int32_t x,y;if(!product(rx+offsets[band+1],angle,true,x)||!product(ry+offsets[band+1],angle,false,y))return false;emit(band,i*2+1,cx+x,cy+y);}}
    for(unsigned i=16;i<18;++i)for(unsigned band=0;band<3;++band)copy(base+band*0x260+i*32,base+band*0x260+15*32,32);
   }else{
    const int offsets[]={-q,0,half,last};for(unsigned pair=0;pair<3;++pair)for(unsigned band=0;band<3;++band){if(band)copy(base+band*0x260+pair*64,base+(band-1)*0x260+pair*64+32,32);else emit(0,pair*2,cx+(pair? sx*(rx-q):0),cy+(pair==2?0:sy*(ry-q)));const int r=offsets[band+1];emit(band,pair*2+1,cx+(pair?sx*(rx+r):0),cy+(pair==2?0:sy*(ry+r)));}
    for(unsigned i=6;i<18;++i)for(unsigned band=0;band<3;++band)copy(base+band*0x260+i*32,base+band*0x260+5*32,32);
   }
  }return true;
 }
 bool edges(){const int radial[]={-style/4,0,style/2,style-style/4};const Word tx=get<Word>(0x5a0)+get<Word>(0x5d4),ty=get<Word>(0x5a4)+get<Word>(0x5d4);
  for(unsigned side=0;side<4;++side){const int px=side==0?w-2*m[1]:side==1?2*m[0]:side==2?m[0]:w-m[1],py=side==0?m[2]:side==1?h-m[3]:side==2?2*m[2]:h-2*m[3],length=side<2?w-2*(m[0]+m[1]):h-2*(m[2]+m[3]);const Word at=0x54d0+side*0x280+b*0x140;
   for(unsigned i=0;i<4;++i)for(unsigned end=0;end<2;++end){int x,y;if(side==0){x=px-int(end)*length;y=py-radial[i];}else if(side==1){x=px+int(end)*length;y=py+radial[i];}else if(side==2){x=px-radial[i];y=py+int(end)*length;}else{x=px+radial[i];y=py-int(end)*length;}xy(at+(i*2+end)*32,integer(Word(x)+tx),integer(Word(y)+ty));}
  }return true;
 }
public:
 Writer(State&ss,const Resources&rr,Object oo):s(ss),r(rr),o(oo){}
 bool execute(Word entry){
  b=get<Word>(0x4ec);if(b>1)return fail(Status::UnsupportedBank,entry);w=get<std::int32_t>(0x5ac);h=get<std::int32_t>(0x5b0);style=get<std::int32_t>(0x5ed0);if(w<0||h<0||w>32767||h>32767||style< -32767||style>32767)return fail(Status::UnsupportedDomain,entry);
  for(unsigned i=0;i<4;++i){m[i]=get<std::int32_t>(0x5eb0+i*4);if(m[i]<0||m[i]>32767)return fail(Status::UnsupportedDomain,entry);}const int dw=2*(m[0]+m[1]),dh=2*(m[2]+m[3]);if(w<dw){m[0]=int(std::int64_t(m[0])*w/dw);m[1]=int(std::int64_t(m[1])*w/dw);}if(h<dh){m[2]=int(std::int64_t(m[2])*h/dh);m[3]=int(std::int64_t(m[3])*h/dh);}
  switch(entry){case 0x167e6c:if(!center(false)||!inner(false))return false;if(get<Word>(0x5e90))return fail(Status::UnsupportedMode,0x16862c);return flat_outer()&&flat_edges();case 0x167ecc:return center(false);case 0x169d18:return inner(false);case 0x16831c:case 0x168320:return flat_outer();case 0x1692e0:return flat_edges();case 0x169950:return center(true)&&inner(true)&&outer()&&edges();case 0x169988:return center(true);case 0x16a868:return inner(true);case 0x16b420:return outer();case 0x16c904:return edges();default:return fail(Status::UnknownEntry,entry);}
 }
};
}
Status run(State&s,const Resources&r,Word entry,Object o) noexcept{if(!owned(s,r,o))return Status::InvalidOwnership;if(s.status!=Status::Ok)return s.status;Writer writer{s,r,o};writer.execute(entry);return s.status;}
}
