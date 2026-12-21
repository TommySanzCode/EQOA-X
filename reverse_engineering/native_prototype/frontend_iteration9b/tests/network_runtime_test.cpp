#include "../native/runtime.hpp"
#include "../native/runtime_issues.hpp"
#include "../native/startup_adapter.hpp"
#include "../../frontend_next_research/network_options/native_index/index_reader.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <vector>

using namespace eqoa_frontend;
namespace fs=std::filesystem;
static unsigned checks=0,frames=0,scenarios=0;
static std::uint32_t pixels[640*448];
static std::int64_t ticks=0;
static fs::path captures;
#define CHECK(x) do{++checks;if(!(x)){std::fprintf(stderr,"FAIL %d: %s (frame %u)\n",__LINE__,#x,frames);std::exit(1);}}while(0)
struct Clock {std::uint64_t value=0xf12300000000ull;unsigned calls=0;};
startup_adapter::RuntimeServices timer(Clock& clock){
    startup_adapter::RuntimeServices s;s.context=&clock;
    s.time=[](void*p){auto& c=*static_cast<Clock*>(p);++c.calls;return c.value;};
    s.time_valid=[](void*){return true;};return s;
}
void write(const fs::path&p,const void*bytes,std::size_t size){
    fs::create_directories(p.parent_path());std::ofstream f(p,std::ios::binary);
    f.write(static_cast<const char*>(bytes),size);f.close();CHECK(bool(f));
}
std::vector<unsigned char> read(const fs::path&p){std::ifstream f(p,std::ios::binary);CHECK(bool(f));return {std::istreambuf_iterator<char>(f),{}};}
RuntimeReport frame(const RuntimeInput&input={},bool boundary=false){
    ticks+=34;auto r=runtime_frame(input,ticks,pixels,640);++frames;
    CHECK(r.missing_assets==0);CHECK(boundary||r.unsupported_effects==0);CHECK(r.phase==RuntimePhase::Title);return r;
}
RuntimeReport key(int value,bool pressed=true,bool boundary=false){
    KeyEvent event{value,pressed};RuntimeInput input{};input.keyboard_events=&event;input.keyboard_count=1;return frame(input,boundary);
}
RuntimeReport pad(bool confirm=false,bool right=false){
    RuntimeInput input{};input.pad_read_ok=true;input.pad.component[6]=confirm?1.f:0.f;input.pad.component[9]=right?1.f:0.f;return frame(input);
}
void capture(const char*name){
    FILE*f=std::fopen((captures/name).string().c_str(),"wb");CHECK(f);CHECK(std::fprintf(f,"P6\n640 448\n255\n")>0);
    std::vector<unsigned char> rgb;rgb.reserve(640*448*3);
    for(auto p:pixels){rgb.push_back(p>>16);rgb.push_back(p>>8);rgb.push_back(p);}
    CHECK(std::fwrite(rgb.data(),1,rgb.size(),f)==rgb.size());CHECK(std::fclose(f)==0);
}
void prepared_fixture(const fs::path&card){
    const auto product=card/preparation::product_id;
    write(product/preparation::product_id,"12345678",8);
    options::Blob blob;options::blob_defaults(blob,0x300);write(product/"game.opt",blob.bytes,sizeof blob.bytes);
}
void startup(preparation::Backend&backend,network_index::Reader&reader,Clock&clock,const fs::path&card){
    runtime_initialize(1);ticks=0;CHECK(runtime_preparation_report().ready);
    CHECK(backend.initialize((card/preparation::product_id).string().c_str()));
    CHECK(runtime_attach_preparation(backend,timer(clock))==0);CHECK(runtime_attach_network(reader));
    CHECK(!runtime_attach_network(reader));CHECK(!runtime_preparation_report().ready);
    for(unsigned i=0;i<180;++i){
        auto p=runtime_preparation_report();if(p.active&&p.node==63)break;
        CHECK(!p.ready&&!p.session_committed);CHECK(!fs::exists(card/preparation::product_id/"session.id"));
        CHECK(runtime_network_report().queries==0&&!runtime_network_report().queried);frame();
        CHECK(i<179);
    }
    CHECK(runtime_preparation_report().node==63&&!runtime_preparation_report().session_committed&&clock.calls==0);
    // Confirm before each of original draw0/draw1 must leave the child active.
    key(KeyCross);CHECK(runtime_preparation_report().active&&!runtime_preparation_report().ready);
    key(KeyCross);CHECK(runtime_preparation_report().active&&!runtime_preparation_report().ready);
    CHECK(clock.calls==1&&runtime_preparation_report().session_committed);
    CHECK(fs::file_size(card/preparation::product_id/"session.id")==8);
    key(KeyEnter);const auto p=runtime_preparation_report();
    CHECK(p.ready&&!p.active&&!p.child_registered&&p.counter==34);
    CHECK(runtime_network_report().queries==0&&!runtime_network_report().queried);
    CHECK(runtime_play_report().requests==0&&runtime_storage_report().session_result==0);
}
void notice(bool absent,std::uint32_t bytes,std::uint32_t queries=1){
    const auto n=runtime_network_report();const auto p=runtime_play_report();
    CHECK(n.attached&&n.queried&&n.completed&&n.absent==absent&&!n.handle_owned);
    CHECK(n.queries==queries&&n.bytes==bytes&&n.close_error==0);
    CHECK(absent?(n.error==ERROR_FILE_NOT_FOUND||n.error==ERROR_PATH_NOT_FOUND):n.error==0);
    CHECK(n.read_boundary==0&&n.count_boundary==0&&n.type0_count==0&&n.original_result==0);
    CHECK(n.notice_configured&&n.notice_visible&&n.notice_focused&&n.notice_boundary==0);
    // Original CountLines/TextBox instruction oracle: English body2+3 rows.
    CHECK(n.notice_rows==5&&n.notice_selection==0&&n.window_margin==24);
    CHECK(n.window_height==133);
    CHECK(p.boundary==RuntimePlayBoundary::Idle&&p.status_queried&&p.session_queried&&p.status_result==0&&p.session_result==1);
}
void detach(){
    CHECK(runtime_detach_network());CHECK(!runtime_network_report().attached);
    CHECK(runtime_detach_network());CHECK(runtime_detach_preparation());CHECK(!runtime_preparation_report().attached);
}
void missing_and_focus(const fs::path&root){
    const auto card=root/"missing";prepared_fixture(card);preparation::Backend backend;Clock clock;
    network_index::Reader reader(card.string().c_str(),network_index::native_platform());startup(backend,reader,clock,card);
    // Source pad iteration delivers Cross before Right. The first changes focus.
    CHECK(pad(true,true).title_selection==0);notice(true,0);
    for(unsigned i=0;i<6;++i){CHECK(pad(true,true).title_selection==0);notice(true,0);}
    capture("play_missing_notice.ppm");CHECK(runtime_play_report().requests==1);
    // Every unsupported source key and all direction keys leave mode0 intact.
    const int ignored[]={0x84,0x85,0x87,0x8a,0x8b,KeyLeft,KeyRight,KeyPadLeft,KeyPadRight,KeyStart};
    for(int k:ignored){
        CHECK(key(k).title_selection==0);notice(true,0);
    }
    key(KeyCross,false);notice(true,0);
    pad();CHECK(pad(true,true).title_selection==1);
    CHECK(!runtime_network_report().notice_visible&&!runtime_network_report().notice_focused);
    CHECK(runtime_network_report().queries==1&&runtime_play_report().requests==1);
    for(unsigned i=0;i<4;++i)CHECK(pad(true,true).title_selection==1);
    pad();CHECK(key(KeyLeft).title_selection==0);
    // A later Play must reread changed on-disk bytes, not reuse completed zero.
    constexpr char type1[]="1,fixture\n";write(card/"BWNETCNF"/"BWNETCNF",type1,sizeof type1-1);
    CHECK(pad(true).title_selection==0);notice(false,sizeof type1-1,2);
    CHECK(runtime_play_report().requests==2);
    key(KeyEnter);CHECK(!runtime_network_report().notice_visible&&!runtime_network_report().notice_focused);
    CHECK(key(KeyRight).title_selection==1);capture("play_notice_closed.ppm");
    detach();++scenarios;
}
void completed_case(const fs::path&root,const char*name,const char*index,const char*capture_name){
    const auto card=root/name;prepared_fixture(card);write(card/"BWNETCNF"/"BWNETCNF",index,std::strlen(index));
    preparation::Backend backend;Clock clock;network_index::Reader reader(card.string().c_str(),network_index::native_platform());
    startup(backend,reader,clock,card);key(KeyCross);notice(false,std::strlen(index));
    for(unsigned i=0;i<6;++i)frame();capture(capture_name);key(KeyEnter);
    CHECK(!runtime_network_report().notice_visible&&!runtime_network_report().notice_focused);
    CHECK(key(KeyRight).title_selection==1);detach();++scenarios;
}
void unsupported_case(const fs::path&root,const char*name,const char*index,network_index::ReadBoundary expected,int count){
    const auto card=root/name;prepared_fixture(card);write(card/"BWNETCNF"/"BWNETCNF",index,std::strlen(index));
    preparation::Backend backend;Clock clock;network_index::Reader reader(card.string().c_str(),network_index::native_platform());
    startup(backend,reader,clock,card);auto r=key(KeyCross,true,true);const auto n=runtime_network_report();
    CHECK(r.unsupported_effects==1);CHECK(n.attached&&n.queried&&!n.completed&&!n.absent&&!n.handle_owned);
    CHECK(n.queries==1&&n.bytes==std::strlen(index)&&n.type0_count==count&&n.read_boundary==int(expected));
    // An incomplete scan's default integer0 must never masquerade as no configs.
    CHECK(n.original_result==0&&!n.notice_configured&&!n.notice_visible&&!n.notice_focused);
    CHECK(runtime_play_report().boundary==RuntimePlayBoundary::NetworkIndexUnavailable);
    CHECK(runtime_play_report().session_queried&&runtime_play_report().session_result==1);
    detach();++scenarios;
}
void changed_session_precedes_scan(const fs::path&root){
    const auto card=root/"changed_session";prepared_fixture(card);preparation::Backend backend;Clock clock;
    network_index::Reader reader(card.string().c_str(),network_index::native_platform());startup(backend,reader,clock,card);
    const auto session=card/preparation::product_id/"session.id";auto original=read(session);const unsigned char changed[8]{};write(session,changed,8);
    key(KeyCross);const auto p=runtime_play_report();CHECK(p.status_queried&&p.status_result==0&&p.session_queried&&p.session_result==0);
    CHECK(p.boundary==RuntimePlayBoundary::MemoryErrorActive&&p.memory_state!=0);
    CHECK(runtime_network_report().queries==0&&!runtime_network_report().queried&&!runtime_network_report().notice_visible);
    write(session,original.data(),original.size());detach();++scenarios;
}
void named_issue_retention(const fs::path&root){
    const auto card=root/"named_issues";prepared_fixture(card);preparation::Backend backend;Clock clock;
    network_index::Reader reader(card.string().c_str(),network_index::native_platform());startup(backend,reader,clock,card);
    CHECK(runtime_issues().count==0);key(KeyRight);CHECK(key(KeyCross,true,true).unsupported_effects==1);
    const auto first=runtime_issues();CHECK(first.count==1&&first.first.action);
    CHECK(std::strcmp(first.first.action,"title.network_setup_handoff")==0);CHECK(first.first.selection==1&&first.first.phase==3&&first.first.source_line>0);
    key(KeyCross,true,true);const auto second=runtime_issues();CHECK(second.count==2&&second.first.frame==first.first.frame&&second.last.frame>first.first.frame);
    CHECK(second.first.source_line==second.last.source_line&&second.first.detail==int(TitleEffectKind::FocusNone));
    detach();++scenarios;
}
int main(int argc,char**argv){
    CHECK(argc==3);const auto root=fs::absolute(argv[1]);captures=fs::absolute(argv[2]);fs::create_directories(root);
    missing_and_focus(root);completed_case(root,"empty","","play_empty_notice.ppm");
    completed_case(root,"type1","1,fixture\n","play_type1_notice.ppm");
    unsupported_case(root,"positive","0,fixture\n",network_index::ReadBoundary::EnvironmentsUnavailable,1);
    unsupported_case(root,"numeric_overflow","2147483648,fixture\n",network_index::ReadBoundary::CountBoundary,0);
    changed_session_precedes_scan(root);
    named_issue_retention(root);
    std::printf("{\"status\":\"passed\",\"checks\":%u,\"rendered_frames\":%u,\"scenarios\":%u,\"real_windows_storage\":true,\"real_index_reads\":true,\"actual_source_assets\":true,\"controlled_test_clock\":true,\"movie_execution\":false,\"xbox_execution\":false,\"ps2_equivalence\":false}\n",checks,frames,scenarios);
}
