#include "update.hpp"
#include <cstring>
namespace eqoa::ntgui_bitmap_updates {namespace {
bool span(const void*p,std::size_t n){return p&&n&&n<=UINTPTR_MAX-reinterpret_cast<std::uintptr_t>(p);}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
template<class T>T get(Object o,Word at){T v;std::memcpy(&v,o.data+at,sizeof v);return v;}
template<class T>void put(Object o,Word at,T v){std::memcpy(o.data+at,&v,sizeof v);}
std::int32_t integer(Word w){std::int32_t v;std::memcpy(&v,&w,4);return v;}
Word half(Word w){return(w>>1)|(w&0x80000000u);}
struct Work {
 State&s;const Services&a;Object o;
 bool okay()const{return s.status==Status::Ok;}
 bool fail(Status v,Word at){if(okay()){s.status=v;s.failed_at=at;}return false;}
 bool bank(Word at,Word&out){out=get<Word>(o,0x4ec);return out<=1||fail(Status::UnsupportedBank,at);}
 bool divide(Word x,Word y,Word at,Word&out){if(!y)return fail(Status::ArithmeticBoundary,at);out=Word(std::int64_t(integer(x))/std::int64_t(integer(y)));return true;}
 bool colors(){Word b;if(!bank(0x15e7cc,b))return false;
  for(unsigned i=0;i<4;++i){const Word from=0x5c0+i*4,to=0xc30+b*0x170+i*0x30;
   for(unsigned j=0;j<3;++j){put<std::uint8_t>(o,to+j,get<std::uint8_t>(o,from+j));++s.color_writes;}
   const Word product=get<Word>(o,0x618)*get<std::uint8_t>(o,from+3);put<std::uint8_t>(o,to+3,std::uint8_t(integer(product)/255));++s.color_writes;
  }return true;
 }
 void uvword(Word at,std::uint64_t mask,std::uint64_t value){put<std::uint64_t>(o,at,(get<std::uint64_t>(o,at)&mask)|value);++s.uv_writes;}
 bool uv(){Word b;if(!bank(0x15eaf4,b))return false;const Word base=0x910+b*0x170,width=get<Word>(o,0xe78)<<4,height=get<Word>(o,0xe7c)<<4;const bool vertical=get<Word>(o,0xe8c)!=0;
  constexpr std::uint64_t U=0xffffffffffffc000ull,V=0xffffffffc000ffffull;
  if(!get<Word>(o,0xe88)){uvword(base+0x360,U,0);uvword(base+0x330,U,0);uvword(base+0x3c0,U,width&0x3ff0u);uvword(base+0x390,U,width&0x3fffu);}
  else{uvword(base+0x3c0,U,0);uvword(base+0x390,U,0);uvword(base+0x360,U,(width-8)&0x3ff8u);uvword(base+0x330,U,(width-8)&0x3fffu);}
  if(vertical){uvword(base+0x330,V,std::uint64_t((height-8)&0x3fff)<<16);uvword(base+0x3c0,V,0);uvword(base+0x360,V,0);uvword(base+0x390,V,std::uint64_t((height-8)&0x3ff8)<<16);}
  else{uvword(base+0x360,V,std::uint64_t(height&0x3fff)<<16);uvword(base+0x390,V,0);uvword(base+0x330,V,0);uvword(base+0x3c0,V,std::uint64_t(height&0x3ff0)<<16);}return true;
 }
 void xy(Word at,Word v){put<std::uint16_t>(o,at,std::uint16_t(v));++s.coordinate_writes;}
 bool geometry(){Word b;if(!bank(0x15e884,b))return false;
  Word w=half(get<Word>(o,0x5ac)),h=half(get<Word>(o,0x5b0));const Word base=0x910+b*0x170;
  Word cx=get<Word>(o,0x5a0)+get<Word>(o,0x5d4)+w+get<Word>(o,0x4dc),cy=get<Word>(o,0x5a4)+get<Word>(o,0x5d4)+h+get<Word>(o,0x4e0);
  const Word doubled=h<<1;
  if(integer(doubled)<=0){xy(base+0x3d2,cy);xy(base+0x3d0,cx);xy(base+0x340,cx);xy(base+0x342,cy);xy(base+0x370,cx);xy(base+0x372,cy);xy(base+0x3a0,cx);xy(base+0x3a2,cy);return uv();}
  Word ratio=0;if(!divide(w*2000u,doubled,0x15e900,ratio))return false;
  cx+=get<Word>(o,0xe9c);cy+=get<Word>(o,0xea0);const Word orientation=get<Word>(o,0xea4),margin=get<Word>(o,0xe98)<<4;Word aspect=get<Word>(o,0xe80);
  const bool inverse=orientation!=0&&orientation!=2;
  if(inverse&&!divide(1000000u,aspect,0x15e98c,aspect))return false;
  if(integer(aspect)<integer(ratio)){h-=margin;if(!divide(h*aspect,1000u,0x15e9ec,w))return false;}
  else{w-=margin;if(!divide(w*1000u,aspect,inverse?0x15e9b4:0x15e978,h))return false;}
  const Word left=cx-w,right=cx+w,top=cy-h,bottom=cy+h;
  if(orientation==0){xy(base+0x3d2,bottom);xy(base+0x370,left);xy(base+0x3a2,top);xy(base+0x3d0,right);xy(base+0x340,left);xy(base+0x342,top);xy(base+0x372,bottom);xy(base+0x3a0,right);}
  else if(orientation==1){xy(base+0x372,bottom);xy(base+0x340,left);xy(base+0x3d2,top);xy(base+0x370,right);xy(base+0x3a0,left);xy(base+0x3a2,top);xy(base+0x342,bottom);xy(base+0x3d0,right);}
  else if(orientation==2){xy(base+0x342,bottom);xy(base+0x3a0,left);xy(base+0x372,top);xy(base+0x340,right);xy(base+0x3d0,left);xy(base+0x3d2,top);xy(base+0x3a2,bottom);xy(base+0x370,right);}
  else{xy(base+0x3a2,bottom);xy(base+0x3d0,left);xy(base+0x342,top);xy(base+0x3a0,right);xy(base+0x370,left);xy(base+0x372,top);xy(base+0x3d2,bottom);xy(base+0x340,right);}
  return uv();
 }
 bool execute(Word entry){
  if(entry==0x15e7cc)return colors();if(entry==0x15e870||entry==0x15e884)return geometry();if(entry==0x15eaf4)return uv();
  if(entry!=0x15dbbc)return fail(Status::UnknownEntry,entry);
  Word parent=0;if(!a.method)return fail(Status::MissingService,0x1c4288);if(!a.method(a.user,0x1c4208,0x80,parent))return fail(Status::ServiceFailure,0x1c4288);
  if(!okay())return false;if(!parent||!a.invoke)return fail(Status::MissingService,parent);const bool result=a.invoke(a.user,parent,o.id);if(!okay())return false;if(!result)return fail(Status::ServiceFailure,parent);++s.completed_services;
  return colors()&&geometry();
 }
};
}
Status run(State&s,const Services&a,Word entry,Object o) noexcept {
 if(!o.id||o.id>=0x80000000u||o.bytes<0xec0||o.bytes>1048576||o.bytes>0x80000000u-o.id||!span(o.data,o.bytes)||overlap(&s,sizeof s,&a,sizeof a)||overlap(&s,sizeof s,o.data,o.bytes)||overlap(&a,sizeof a,o.data,o.bytes))return Status::InvalidOwnership;
 if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=entry;}return s.status;}if(s.status!=Status::Ok)return s.status;
 s.busy=true;struct Guard{State&s;~Guard(){s.busy=false;}}guard{s};Work w{s,a,o};w.execute(entry);return s.status;
}
}
