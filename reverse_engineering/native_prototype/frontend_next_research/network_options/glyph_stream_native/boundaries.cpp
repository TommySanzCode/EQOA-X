#include "stream.hpp"
#include <iostream>
#include <fstream>
#include <iterator>
#include <vector>
#include <string>
#include <cstdlib>
using namespace eqoa::network_glyph_stream;
static unsigned checks=0;
static void require(bool value,const char* name){++checks;if(!value){std::cerr<<name<<'\n';std::exit(2);}}
static Context context(){Context c;for(unsigned i=0;i<4;++i){c.glyph.column[i].v[i]=1;c.projection.column[i].v[i]=1;c.color.v[i]=1;}return c;}
static std::vector<uint8_t> image(const Stream& s){const auto* p=reinterpret_cast<const uint8_t*>(&s);return {p,p+sizeof s};}
static bool noop(void*,const Event&){return true;}
struct Failure{unsigned calls=0,at=0;Stream* stream=nullptr;font::Bytes text{};unsigned reentry=0;};
static bool injected(void* p,const Event&){
    auto& f=*static_cast<Failure*>(p);++f.calls;
    if(f.reentry==1){Sink sink{p,injected};require(f.stream->draw(f.text,4096,sink).fault==Fault::Reentrant,"recursive draw rejection");}
    if(f.reentry==2){const Context c=context();require(f.stream->configure(c)==Fault::Reentrant,"recursive configure rejection");}
    if(f.reentry==3){const Context c=context();require(f.stream->bind({},c,{})==Fault::Reentrant,"recursive bind rejection");}
    return !f.at||f.calls!=f.at;
}
int main(int argc,char** argv){
    if(argc!=2)return 1;
    std::ifstream in(argv[1],std::ios::binary);if(!in)return 1;
    std::vector<uint8_t> raw(std::istreambuf_iterator<char>(in),{}),scratch(8192,0xa5);const auto original=raw;
    const font::Bytes font{raw.data(),raw.size()};const Scratch storage{scratch.data(),scratch.size()};const Context c=context();const uint8_t text[]{'A','B','B','A',0};const font::Bytes owned{text,sizeof text};const Sink sink{nullptr,noop};
    {Stream s;require(s.draw(owned,4096,sink).fault==Fault::NotBound,"unbound draw");require(s.configure(c)==Fault::NotBound,"unbound configure");}
    for(unsigned mode=0;mode<7;++mode){
        Stream s;const auto before=image(s);Fault status=Fault::None;
        if(mode==0)status=s.bind(font,c,{nullptr,8192});
        if(mode==1)status=s.bind(font,c,{scratch.data(),8191});
        if(mode==2)status=s.bind(font,c,{raw.data(),8192});
        if(mode==3)status=s.bind(font,c,{reinterpret_cast<uint8_t*>(&s),8192});
        if(mode==4)status=s.bind({reinterpret_cast<const uint8_t*>(&s),sizeof s},c,storage);
        if(mode==5)status=s.bind(font,*reinterpret_cast<const Context*>(&s),storage);
        if(mode==6)status=s.bind(font,*reinterpret_cast<const Context*>(scratch.data()),storage);
        require(status==Fault::InvalidInput,"bind ownership rejection");require(image(s)==before,"bind rejection preserves full object");
    }
    {Stream s;Context bad=c;uint32_t word=0x7fc00000;std::memcpy(&bad.glyph.column[0].v[0],&word,4);const auto before=image(s);require(s.bind(font,bad,storage)==Fault::InvalidGeometry,"nonfinite bind");require(image(s)==before,"nonfinite bind unchanged");}
    {Stream s;std::vector<uint8_t> invalid(96);invalid[0]=1;const auto before=image(s);require(s.bind({invalid.data(),invalid.size()},c,storage)==Fault::InvalidFont,"invalid PF header");require(image(s)==before,"invalid font preserves full object");}
    {Stream s;require(s.bind(font,c,storage)==Fault::None,"valid bind");const auto before=image(s);require(s.bind(font,c,storage)==Fault::AlreadyBound,"no rebind");require(image(s)==before,"rebind unchanged");}
    for(unsigned mode=0;mode<11;++mode){
        Stream s;require(s.bind(font,c,storage)==Fault::None,"draw fixture bind");const auto before=image(s);const auto pixels=scratch;Result result;
        const uint8_t controls[]{'A',7,'a','B',0},unterminated[]{'A','B'},empty[]{0};
        if(mode==0)result=s.draw({nullptr,1},4096,sink);
        if(mode==1)result=s.draw({text,0},4096,sink);
        if(mode==2)result=s.draw({unterminated,sizeof unterminated},4096,sink);
        if(mode==3)result=s.draw(owned,4097,sink);
        if(mode==4)result=s.draw(owned,4096,{});
        if(mode==5)result=s.draw({reinterpret_cast<const uint8_t*>(&s),sizeof s},4096,sink);
        if(mode==6)result=s.draw({raw.data(),32},4096,sink);
        if(mode==7)result=s.draw({scratch.data(),32},4096,sink);
        if(mode==8)result=s.draw({controls,sizeof controls},4096,sink);
        if(mode==9)result=s.draw({empty,1},4096,sink,true);
        if(mode==10)result=s.draw(owned,4096,*reinterpret_cast<const Sink*>(scratch.data()));
        require(result.fault==(mode==8?Fault::UnsupportedControl:mode==9?Fault::ResumeMismatch:Fault::InvalidInput),"draw invalid input status");
        require(image(s)==before,"draw rejection preserves object");require(scratch==pixels,"draw rejection preserves scratch");require(raw==original,"draw rejection preserves PF");
    }
    for(unsigned mode=0;mode<4;++mode){
        Stream s;require(s.bind(font,c,storage)==Fault::None,"snapshot fixture bind");const auto before=image(s);Snapshot* output=mode==0?reinterpret_cast<Snapshot*>(&s):mode==1?reinterpret_cast<Snapshot*>(raw.data()):mode==2?reinterpret_cast<Snapshot*>(scratch.data()):reinterpret_cast<Snapshot*>(reinterpret_cast<uint8_t*>(&s)+sizeof s-4);
        require(s.snapshot(*output)==Fault::InvalidInput,"snapshot overlap");require(image(s)==before,"snapshot overlap preserves object");require(raw==original,"snapshot overlap preserves PF");
    }
    for(unsigned mode=0;mode<4;++mode){
        Stream s;require(s.bind(font,c,storage)==Fault::None,"configure fixture bind");const auto before=image(s);Fault status;
        Context bad=c;
        if(mode==0)status=s.configure(*reinterpret_cast<const Context*>(&s));
        else if(mode==1)status=s.configure(*reinterpret_cast<const Context*>(raw.data()));
        else if(mode==2)status=s.configure(*reinterpret_cast<const Context*>(scratch.data()));
        else {uint32_t w=0x7f800000;std::memcpy(&bad.position.v[0],&w,4);status=s.configure(bad);}
        require(status==(mode==3?Fault::InvalidGeometry:Fault::InvalidInput),"configure invalid status");require(image(s)==before,"configure invalid unchanged");
    }
    for(unsigned at=1;at<=4;++at){
        Stream s;require(s.bind(font,c,storage)==Fault::None,"failure fixture bind");Failure f;f.at=at;const Sink failure{&f,injected};const Result r=s.draw(owned,4096,failure);Snapshot state;s.snapshot(state);
        require(r.fault==Fault::SinkFailure&&r.source_result==-1,"sink failure explicit");require(f.calls==at,"stop at real failed event");require(r.used_qwords==(at==1?0:at==2?8:at==3?45:49),"retained completed command budget");
        for(float v:state.position.v)require(v==0,"uncommitted failed geometry cursor");
        const auto before=image(s);const Result again=s.draw(owned,4096,failure);require(again.fault==Fault::SinkFailure&&f.calls==at,"sticky sink failure no replay");require(image(s)==before,"sticky failure state unchanged");
    }
    for(unsigned kind=1;kind<=3;++kind){
        Stream s;require(s.bind(font,c,storage)==Fault::None,"reentry fixture bind");Failure f;f.stream=&s;f.text=owned;f.reentry=kind;const Sink failure{&f,injected};const Result r=s.draw(owned,4096,failure);
        require(r.fault==Fault::Reentrant&&r.source_result==-1&&f.calls==1&&r.used_qwords==0,"outer call preserves recursive fault");
    }
    {Stream s;require(s.bind(font,c,storage)==Fault::None,"resume fixture bind");const Result partial=s.draw(owned,89,sink);require(partial.source_result==1&&partial.cursor==1,"real partial");
     const uint8_t copied[]{'A','B','B','A',0};const auto before=image(s);require(s.draw({copied,sizeof copied},4096,sink,true).fault==Fault::ResumeMismatch,"resume different owner rejected");require(image(s)==before,"mismatched resume unchanged");
     require(s.draw(owned,4096,sink,true).source_result==0,"valid same-owner resume");Snapshot prior;s.snapshot(prior);Context next=c;next.position.v[0]=-17.375f;next.position.v[1]=3.125f;
     require(s.configure(next)==Fault::None,"new label context");Snapshot now;s.snapshot(now);require(std::memcmp(prior.rows,now.rows,sizeof now.rows)==0&&std::memcmp(prior.order,now.order,sizeof now.order)==0,"configure retains cache");require(now.position.v[0]==-17.375f&&now.position.v[1]==3.125f,"configure changes exact fractional cursor");}
    require(raw==original,"whole suite preserves immutable PF");
    std::cout<<"{\"status\":\"passed\",\"checks\":"<<checks<<",\"stream_bytes\":"<<sizeof(Stream)<<",\"scratch_bytes\":8192}\n";
}
