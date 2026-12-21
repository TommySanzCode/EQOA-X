#include "layout.hpp"
#include "../label_lifecycle_native/font_measure.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_label_layout {
namespace {
bool span(const void* p,std::size_t n){return !n||(p&&std::uintptr_t(p)<=UINTPTR_MAX-(n-1));}
bool overlap(const void* a,std::size_t an,const void* b,std::size_t bn){if(!an||!bn)return false;auto x=std::uintptr_t(a),y=std::uintptr_t(b);return x<=y?y-x<an:x-y<bn;}
Word word(const Object&o,std::size_t at){Word w;std::memcpy(&w,o.data+at,4);return w;}
std::int32_t integer(Word w){std::int32_t v;std::memcpy(&v,&w,4);return v;}
std::int32_t get(const Object&o,std::size_t at){return integer(word(o,at));}
void put(const Object&o,std::size_t at,Word w){std::memcpy(o.data+at,&w,4);}
float real(Word w){float v;std::memcpy(&v,&w,4);return v;}
Status fail(State&s,Status v){if(s.status==Status::Ok)s.status=v;return s.status;}
bool bound(std::int32_t v){return v>=-1048576&&v<=1048576;}
bool geometry(const Object&o){const unsigned fields[]={0x5a0,0x5a4,0x5ac,0x5b0,0x5d4,0x8d4,0x98c,0x990,0x994,0x998,0x99c,0x9a0};for(auto at:fields)if(!bound(get(o,at)))return false;return true;}
bool resolve_text(void* p,Word id,ntgui_label::String&out){auto&t=*static_cast<Text*>(p);if(id!=t.id)return false;out={id,const_cast<std::uint8_t*>(t.bytes.data),t.bytes.size};return true;}
struct Engine {
 State&s;const Services&svc;Object o;Bytes font;Text text;ntgui_text_draw::State&cache;
 bool layout(){
  const Word id=word(o,0x924);if(!id)return true;
  if(id!=text.id){fail(s,Status::TextBinding);return false;}
  if(!geometry(o)){fail(s,Status::LayoutBoundary);return false;}
  Word bounds[4];ntgui_label::FontMeasurement context{font,&cache,&text,resolve_text};
  // Source152a00/1003c8 uses the live shared scale/spacing cache; no extra
  // ellipsis query is made here. Ordinary supported bounds have top/left0.
  if(ntgui_label::measure_font(context,id,word(o,0x9b8),word(o,0x9ac),bounds)!=ntgui_label::Status::Ok){fail(s,Status::MeasurementBoundary);return false;}
  ntgui_text::Measure measured{std::int32_t(real(bounds[3])-real(bounds[2])),std::int32_t(real(bounds[1])-real(bounds[0]))};
  put(o,0x914,Word(measured.height));put(o,0x910,Word(measured.width));
  const auto mode=get(o,0x9b4);
  if(mode==1&&word(o,0x9d0)){
   const auto available=get(o,0x5ac)-2*get(o,0x8d4)-2*get(o,0x99c)-get(o,0x98c)-get(o,0x990);
   if(available<measured.width){
    std::size_t cursor=0;std::int64_t total=0;
    network_font_native::Collection collection(font);
    while(cursor<text.bytes.size&&text.bytes.data[cursor]){
     network_font_native::CursorResult c;
     if(network_font_native::next_utf8(text.bytes,cursor,c)!=network_font_native::Status::Ok){fail(s,Status::TruncationBoundary);return false;}
     cursor=c.cursor;network_font_native::Glyph g;
     if(collection.lookup(c.code,g)!=network_font_native::Status::Ok){fail(s,Status::TruncationBoundary);return false;}
     const auto raw=std::uint16_t(Word(std::int32_t(g.metrics[6]))<<4);std::int16_t short_advance;std::memcpy(&short_advance,&raw,2);
     const auto advance=std::int32_t(short_advance)+(c.code<128?get(o,0x9ac):0);
     const float scaled=float(advance)*real(word(o,0x9b8));
     total+=std::int32_t(scaled);
     if(total<INT32_MIN||total>INT32_MAX){fail(s,Status::TruncationBoundary);return false;}
     // The source subtraction is a 32-bit SUBU before signed comparison.
     const auto room=integer(Word(available)-word(o,0x930));
     if(room<total||cursor==text.bytes.size||!text.bytes.data[cursor])break;
    }
    put(o,0x92c,Word(cursor));put(o,0x97c,1);
   }else put(o,0x97c,0);
  }else put(o,0x97c,0);
  if(!word(o,0x97c))put(o,0x92c,0x7fffffff);
  const auto x=get(o,0x5a0),y=get(o,0x5a4),bias=get(o,0x5d4),border=get(o,0x8d4),px=get(o,0x99c),py=get(o,0x9a0);
  if(mode==0){
   put(o,0x918,Word(x+bias+border+px+get(o,0x98c)));
   put(o,0x91c,Word(y+bias+border+py+get(o,0x994)));
   const auto w=integer(word(o,0x910)+Word(2*(px+border))+word(o,0x990)+word(o,0x98c));
   const auto h=integer(word(o,0x914)+Word(2*(py+border))+word(o,0x998)+word(o,0x994));
   if(!svc.resize){fail(s,Status::MissingService);return false;}
   const bool ok=svc.resize(svc.user,o,w,h);if(!ok)fail(s,Status::ServiceFailure);return s.status==Status::Ok;
  }
  if(mode!=1)return true;
  const auto horizontal=get(o,0x9a4),vertical=get(o,0x9a8);
  std::int32_t pen_x=x+bias+get(o,0x98c)+border+px;
  if(!word(o,0x97c)&&horizontal==1)pen_x=x+bias+((get(o,0x5ac)-measured.width)>>1);
  else if(!word(o,0x97c)&&horizontal==2)pen_x=x+bias+get(o,0x5ac)-border-px-get(o,0x990)-measured.width;
  put(o,0x918,Word(pen_x));
  std::int32_t pen_y;
  if(vertical==3)pen_y=y+bias+border+py;
  else if(vertical==4)pen_y=y+bias+get(o,0x5b0)-border-py-measured.height;
  else pen_y=y+bias+((get(o,0x5b0)-measured.height)>>1);
  put(o,0x91c,Word(pen_y));return true;
 }
};
}
Status run(State&s,const Services&svc,Word entry,Object o,Bytes font,Text text,ntgui_text_draw::State&cache,Result&result) noexcept {
 if(s.status!=Status::Ok)return s.status;
 if(s.busy)return fail(s,Status::Reentrant);
 // Every mutable region is disjoint from other mutable and borrowed inputs.
 const void* ptr[]={&s,&cache,&result,o.data,&svc,font.data,text.bytes.data};
 const std::size_t len[]={sizeof s,sizeof cache,sizeof result,o.bytes,sizeof svc,font.size,text.bytes.size};
 for(unsigned i=0;i<7;++i)if(!span(ptr[i],len[i]))return Status::InvalidOwnedInput;
 for(unsigned i=0;i<4;++i)for(unsigned j=i+1;j<7;++j)if(overlap(ptr[i],len[i],ptr[j],len[j]))return Status::InvalidOwnedInput;
 if(!o.id||!o.data||o.bytes<2528)return Status::InvalidOwnedInput;
 if(entry!=0x154988&&entry!=0x154684&&entry!=0x15439c)return fail(s,Status::UnknownEntry);
 s.busy=true;bool ok=true;
 const bool work=entry!=0x15439c||word(o,0x98)!=0;
 if(work&&entry!=0x154988){
  if(!svc.inherited_layout){fail(s,Status::MissingService);ok=false;}
  else{ok=svc.inherited_layout(svc.user,o);if(!ok)fail(s,Status::ServiceFailure);ok=ok&&s.status==Status::Ok;}
 }
 if(ok&&work){Engine engine{s,svc,o,font,text,cache};ok=engine.layout();}
 if(ok&&s.status==Status::Ok)result={entry==0x15439c?1u:0u,entry==0x15439c?word(o,0x97c):0u};
 s.busy=false;return s.status;
}
}
