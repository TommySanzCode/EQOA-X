#include "../xbox/run_log.hpp"
#include "../xbox/checkpoint_record.hpp"
#include "../native/render_profile.hpp"
#include "../xbox/phase_performance.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>
using namespace eqoa_runtime_xbox;
namespace cp=checkpoint_record;
namespace rp=eqoa_frontend::render_profile;
std::uint64_t now=0;
std::uint64_t clock_read(void*){return now;}
std::vector<unsigned char> read(const std::string&p){std::ifstream f(p,std::ios::binary);return {std::istreambuf_iterator<char>(f),{}};}
int main(int argc,char**argv){
    assert(argc==2);std::string path=argv[1];
    rp::set_clock(clock_read,nullptr);rp::reset_frame();
    {rp::Scope a(rp::Part::TextDraw);now=10;{rp::Scope b(rp::Part::TextDraw);now=20;}now=30;}
    auto r=rp::report();assert(r.parts[unsigned(rp::Part::TextDraw)].calls==2);assert(r.parts[unsigned(rp::Part::TextDraw)].microseconds==30);
    rp::reset_frame();rp::set_clock(nullptr,nullptr);{rp::Scope a(rp::Part::Clear);}assert(rp::report().parts[0].calls==1&&rp::report().parts[0].microseconds==0);
    PhasePerformance pipeline;
    pipeline.add(1,150,12,183,4,7,5,17);
    for(unsigned i=0;i<1728000;++i)pipeline.add(3,4,8,33,2,3,5,17);
    assert(pipeline.phases[1].frames==1&&pipeline.phases[1].render==150);
    assert(pipeline.phases[3].frames==1728000&&pipeline.phases[3].cycle==57024000);
    assert(pipeline.phases[3].ui_sleep==29376000&&pipeline.phases[3].audio==3456000);
    pipeline.add(0,0xffffffffu,0xffffffffu,0xffffffffu,0xffffffffu,0xffffffffu,0xffffffffu,0xffffffffu);
    pipeline.add(0,0xffffffffu,0xffffffffu,0xffffffffu,0xffffffffu,0xffffffffu,0xffffffffu,0xffffffffu);
    assert(pipeline.phases[0].cycle==8589934590ull&&pipeline.phases[0].max_cycle==0xffffffffu);
    pipeline.add(5,1,1,1,1,1,1,1);assert(pipeline.invalid_phases==1);
    char formatted[512];assert(pipeline.format(1,formatted,sizeof formatted)>0);
    assert(std::strstr(formatted,"pipeline_phase=1 frames=1"));assert(std::strstr(formatted,"scanout_wait=5 ui_sleep=17"));
    assert(pipeline.format(4,formatted,sizeof formatted)==0&&formatted[0]==0);
    assert(pipeline.format(1,formatted,1)==-1&&formatted[0]==0);
    assert(pipeline.format(5,formatted,sizeof formatted)==-1&&pipeline.format(1,nullptr,0)==-1);
    unsigned char record[cp::slot_bytes];assert(cp::encode(record,1,"payload",7));assert(cp::valid(record,sizeof record));
    for(unsigned i=0;i<cp::header_bytes+7;++i){record[i]^=1;assert(!cp::valid(record,sizeof record));record[i]^=1;}
    assert(!cp::valid(record,sizeof record-1));assert(!cp::encode(record,0,"payload",7));
    assert(run_log_initialize(path.c_str()));
    for(unsigned i=0;i<100;++i)run_log("EVENT index=%u",i);
    auto s=run_log_status();assert(s.records==64&&s.limit_reached&&!s.enabled&&s.error==0);
    assert(run_log_checkpoint("running","phase=1"));
    run_log("UNRESOLVED_SERVICE count=1 action=title.network_setup_handoff");
    assert(run_log_checkpoint("service_boundary","phase=3 first_action=title.network_setup_handoff"));
    auto bytes=read(path+".status");assert(bytes.size()==8192);
    assert(cp::valid(bytes.data(),4096)&&cp::valid(bytes.data()+4096,4096));
    std::string payload(reinterpret_cast<char*>(bytes.data()+4096+16),cp::get(bytes.data()+4096+8));
    assert(payload.find("omitted=38")!=std::string::npos);assert(payload.find("stopped=0")!=std::string::npos);
    assert(payload.find("first_issue=UNRESOLVED_SERVICE count=1")!=std::string::npos);
    run_log("STOP test completed");assert(run_log_checkpoint("frontend_loop_ended","phase=3",true));
    bytes=read(path+".status");assert(cp::get(bytes.data()+4)==3&&cp::get(bytes.data()+4096+4)==2);
    payload.assign(reinterpret_cast<char*>(bytes.data()+16),cp::get(bytes.data()+8));
    assert(payload.find("stopped=1")!=std::string::npos&&payload.find("first_issue=UNRESOLVED_SERVICE count=1")!=std::string::npos);
    // A partial overwrite/corrupt latest slot must leave an independently valid previous record.
    bytes[20]^=1;assert(!cp::valid(bytes.data(),4096)&&cp::valid(bytes.data()+4096,4096));
    assert(read(path).size()==s.bytes);assert(run_log_status().records==64);
    assert(!run_log_checkpoint("invalid",nullptr));assert(run_log_checkpoint_status().error!=0);
    for(const char* failure:{"BGM stage=service_failed", "BGM stage=attach_failed", "UI_AUDIO_FAILED result=queue"}){
        path+="_next";assert(run_log_initialize(path.c_str()));
        run_log("%s",failure);assert(run_log_checkpoint("failure","phase=3",true));
        bytes=read(path+".status");assert(cp::valid(bytes.data(),bytes.size()));
        payload.assign(reinterpret_cast<char*>(bytes.data()+16),cp::get(bytes.data()+8));
        assert(payload.find(std::string("first_issue=")+failure)!=std::string::npos);
    }
    std::puts("diagnostics: nested timing, disabled clock, 23 corruption cases, capped-log continuation, first issue retention, final status and prior-slot recovery passed");
}
