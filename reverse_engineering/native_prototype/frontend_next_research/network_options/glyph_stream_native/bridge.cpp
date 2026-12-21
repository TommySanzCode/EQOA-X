#include "stream.hpp"
#include <fstream>
#include <iostream>
#include <iterator>
#include <new>
#include <string>
#include <vector>
using namespace eqoa::network_glyph_stream;
static void read_float(float& f){uint32_t w;std::cin>>w;std::memcpy(&f,&w,4);}
static bool collect(void* p,const Event& e){
    auto& words=*static_cast<std::vector<uint64_t>*>(p);
    const uint64_t head[]{uint64_t(e.kind),e.code,e.record,e.slot,e.qwords,e.face};
    for(uint64_t w:head)words.push_back(w);
    if(e.kind==Kind::Palette||e.kind==Kind::Upload){words.push_back(e.byte_count);for(size_t i=0;i<e.byte_count;++i)words.push_back(e.bytes[i]);}
    else if(e.kind==Kind::Material){words.push_back(e.tex1);words.push_back(e.tex0);}
    else if(e.kind==Kind::Geometry){
        const auto& g=*e.geometry;words.push_back(g.clamp);words.push_back(g.gif_tag);words.push_back(g.gif_registers);
        for(float v:g.position.v)words.push_back(geo::bits(v));
        for(const auto& v:g.vertex){for(unsigned i=0;i<3;++i)words.push_back(geo::bits(v.stq[i]));for(auto w:v.rgba)words.push_back(w);for(auto w:v.xyz)words.push_back(w);}
    }
    return true;
}
int main(int argc,char** argv){
    if(argc!=2)return 2;
    Stream stream;std::vector<uint8_t> font_bytes,text,scratch(8192);std::string command;
    while(std::cin>>command){
        if(command=="init"){
            std::string name;std::cin>>name;std::ifstream in(std::string(argv[1])+"/"+name,std::ios::binary);
            if(!in)return 3;
            font_bytes.assign(std::istreambuf_iterator<char>(in),{});
            Context context;for(auto* matrix:{&context.glyph,&context.projection})for(auto& c:matrix->column)for(float& v:c.v)read_float(v);
            for(float& v:context.position.v)read_float(v);
            for(float& v:context.color.v)read_float(v);
            read_float(context.extra_advance);std::cin>>context.advance_override;
            stream.~Stream();new(&stream)Stream;
            if(stream.bind({font_bytes.data(),font_bytes.size()},context,{scratch.data(),scratch.size()})!=Fault::None)return 4;
        }else if(command=="draw"){
            uint32_t cap,resume;std::string hex;std::cin>>cap>>resume>>hex;
            std::vector<uint8_t> next;for(size_t i=0;i<hex.size();i+=2)next.push_back(uint8_t(std::stoul(hex.substr(i,2),nullptr,16)));
            if(resume){if(text!=next)return 5;}else text=next;
            std::vector<uint64_t> events;Sink sink{&events,collect};const Result result=stream.draw({text.data(),text.size()},cap,sink,resume!=0);
            Snapshot state;if(stream.snapshot(state)!=Fault::None)return 6;
            std::cout<<result.source_result<<' '<<uint32_t(result.fault)<<' '<<result.used_qwords<<' '<<result.cursor;
            for(auto index:state.order){const Row& r=state.rows[index];std::cout<<' '<<index<<' '<<r.code<<' '<<r.uploaded<<' '<<uint32_t(r.slot)<<' '<<r.face<<' '<<r.bitmap<<' '<<r.metrics;}
            for(auto w:state.layout)std::cout<<' '<<w;
            std::cout<<' '<<state.current_face<<' '<<state.material_pending;
            for(float v:state.position.v)std::cout<<' '<<geo::bits(v);
            std::cout<<' '<<events.size();for(auto w:events)std::cout<<' '<<w;std::cout<<'\n';
        }else return 7;
    }
    return std::cin.eof()?0:8;
}
