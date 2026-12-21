#include "loader.hpp"
#include <cstring>
namespace eqoa_netcnf_loader {namespace {
constexpr char magic[]="# <Sony Computer Entertainment Inc.>";
static_assert(sizeof(magic)==37,"The original comparison is 36 bytes, no newline");
bool negative(Word value){return (value&0x80000000u)!=0;}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return an&&bn&&(x<=y?y-x<an:x-y<bn);}
Result stop(Workspace&w,Boundary b){w.busy=false;w.result.boundary=b;return w.result;}
bool diagnostic(const Services&s,Diagnostic kind,Word first=0,Word second=0){return s.diagnostic&&s.diagnostic(s.user,kind,first,second);}
struct ParserContext {const Services& services;Word callback;};
bool classify(void*p,int c,Word& result){auto&s=static_cast<ParserContext*>(p)->services;return s.classification&&s.classification(s.user,c,result);}
bool statement(void*p,Environment&e,Word argument,Word& result){auto&c=*static_cast<ParserContext*>(p);return c.services.statement&&c.services.statement(c.services.user,e,c.callback,argument,result);}
bool line(Environment&e,Word callback,Word argument,const Services&s,Workspace&w){
 ParserContext context{s,callback};eqoa_netcnf_parser::Services parser{&context,nullptr,classify,statement};
 const auto r=eqoa_netcnf_parser::tokenize(e,w.line_end,argument,parser);
 if(r.boundary!=eqoa_netcnf_parser::Boundary::None){w.parser_boundary=r.boundary;return false;}
 w.sum+=r.value;return true;
}
}
Result select_read(Environment&e,Word path,bool attachment,const Services&s,Read& output){
 if(!e.valid())return {Boundary::InvalidEnvironment,0};
 Read next;
 const Reader reader=attachment&&!e.word(0x24)?Reader::Identity:Reader::Plain;
 if(!s.read||!s.read(s.user,reader,path,next))return {Boundary::MissingReader,0};
 output=next;
 if(negative(next.result))e.word(0x2c,e.word(0x2c)+1);
 return {Boundary::None,next.result};
}
Result cleanup(const Services&s,Workspace&w){
 if(w.busy)return {Boundary::Reentrant,0};
 if(!w.started||w.finished)return w.result;
 w.busy=true;
 if(w.owns_buffer||w.cleanup_stage){
  if(w.cleanup_stage==0){
   if(!s.acquire||!s.acquire(s.user,w.saved_lock))return stop(w,Boundary::MissingAcquire);
   w.cleanup_stage=1;
  }
  if(w.cleanup_stage==1){
   if(!s.free||!s.free(s.user,w.input.handle))return stop(w,Boundary::MissingFree);
   w.owns_buffer=false;w.input.data=nullptr;w.input.capacity=0;w.cleanup_stage=2;
  }
  if(w.cleanup_stage==2){
   if(!s.release||!s.release(s.user,w.saved_lock))return stop(w,Boundary::MissingRelease);
   w.cleanup_stage=3;
  }
 }
 if(w.result.boundary==Boundary::MissingAcquire||w.result.boundary==Boundary::MissingFree||w.result.boundary==Boundary::MissingRelease)w.result.boundary=Boundary::None;
 w.busy=false;w.finished=true;return w.result;
}
Result load(Environment&e,Word path,Word callback,Word argument,const Services&s,Workspace&w){
 if(w.busy)return {Boundary::Reentrant,0};
 if(w.started)return {Boundary::AlreadyStarted,0};
 if(!e.valid())return {Boundary::InvalidEnvironment,0};
 w.started=w.busy=true;
 if(e.word(0x28)&&!diagnostic(s,Diagnostic::Path,e.word(0)?e.word(0):0x9e7c,path?path:0x9e7c))return stop(w,Boundary::MissingDiagnostic);
 if(!s.resolve||!s.resolve(s.user,e,path,w.resolved))return stop(w,Boundary::MissingResolver);
 if(!w.resolved){w.result.value=0xffffffffu;w.busy=false;w.finished=true;return w.result;}
 if(e.word(0x28)){
  const Diagnostic mode=callback==0x5c4c?Diagnostic::NetMode:callback==0x5dd0?Diagnostic::AttachMode:callback==0x5ff8?Diagnostic::DialMode:Diagnostic::UnknownMode;
  if(!diagnostic(s,Diagnostic::Reading,w.resolved)||!diagnostic(s,mode)||!diagnostic(s,Diagnostic::Newline))return stop(w,Boundary::MissingDiagnostic);
 }
 e.word(0x38,w.resolved);
 const auto read=select_read(e,w.resolved,callback==0x5dd0,s,w.input);
 if(read.boundary!=Boundary::None)return stop(w,read.boundary);
 if(negative(read.value)){
  if(!diagnostic(s,Diagnostic::ReadError,e.word(0x38),read.value))return stop(w,Boundary::MissingDiagnostic);
  w.result.value=0xffffffffu;w.busy=false;w.finished=true;return w.result;
 }
 w.owns_buffer=true;
 // Bounds are native ownership gates, not original numeric return values.
 if(w.input.result>w.input.capacity||(w.input.result&&(!w.input.data||!w.input.handle))||
    std::uint64_t(w.input.handle)+w.input.result>0x100000000ull||
    reinterpret_cast<std::uintptr_t>(w.input.data)>UINTPTR_MAX-w.input.result||
    overlap(w.input.data,w.input.result,e.bytes,0x870)||overlap(w.input.data,w.input.result,&w,sizeof(w)))
  return stop(w,Boundary::ReadStorage);
 e.word(0x3c,0);
 if(!e.word(0x20)&&(w.input.result<36||std::memcmp(w.input.data,magic,36))){
  if(!diagnostic(s,Diagnostic::MagicPrefix))return stop(w,Boundary::MissingDiagnostic);
  for(Word i=0;i<w.input.result&&i<36;++i){const Word c=w.input.data[i];if(!diagnostic(s,Diagnostic::MagicByte,c>=32&&c<127?c:63))return stop(w,Boundary::MissingDiagnostic);}
  if(!diagnostic(s,Diagnostic::MagicSuffix))return stop(w,Boundary::MissingDiagnostic);
  w.result.value=0xfffffff1u;
 }else{
  while(w.read_offset<w.input.result){
   const auto c=w.input.data[w.read_offset++];
   if(c=='\n'){
    e.word(0x3c,e.word(0x3c)+1);
    if(w.line_end>0x40&&e.bytes[w.line_end-1]=='\\')--w.line_end;
    else {if(!line(e,callback,argument,s,w))return stop(w,Boundary::ParserService);w.line_end=0x40;}
   }else if(w.line_end<0x43f&&c!='\r')e.bytes[w.line_end++]=c;
  }
  if(w.line_end>0x40&&!line(e,callback,argument,s,w))return stop(w,Boundary::ParserService);
  w.result.value=w.sum;
 }
 w.busy=false;return cleanup(s,w);
}
}
