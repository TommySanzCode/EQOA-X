#include "../native/runtime.hpp"
#include "../native/startup_adapter.hpp"
#include "../native/startup_title.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <vector>

using namespace eqoa_frontend;
namespace fs=std::filesystem;
static unsigned checks=0,frames=0,session_opens=0;
static std::uint32_t pixels[640*448];
static std::int64_t ticks=0;
static fs::path captures;
#define CHECK(x) do{++checks;if(!(x)){std::fprintf(stderr,"FAIL %d: %s\n",__LINE__,#x);std::exit(1);}}while(0)
struct Clock {std::uint64_t time=0xf12300000000ull;bool valid=true;unsigned calls=0;};
startup_adapter::RuntimeServices timer(Clock& clock){
    startup_adapter::RuntimeServices s;s.context=&clock;
    s.time=[](void*p){auto& c=*static_cast<Clock*>(p);++c.calls;return c.time;};
    s.time_valid=[](void*p){return static_cast<Clock*>(p)->valid;};return s;
}
struct Audit {preparation::Platform real=preparation::native_platform();unsigned fail_waits=0;};
preparation::Platform audited(Audit& audit){
    auto p=audit.real;p.context=&audit;
    p.open=[](const char*path,DWORD access,DWORD share,DWORD create,void*context){
        auto& a=*static_cast<Audit*>(context);
        if(std::strstr(path,"session.id")&&(access&GENERIC_WRITE)){
            CHECK(runtime_preparation_report().node==63);++session_opens;
        }
        return a.real.open(path,access,share,create,a.real.context);
    };
    p.wait=[](HANDLE h,DWORD delay,void*context)->DWORD{
        auto& a=*static_cast<Audit*>(context);
        if(delay==INFINITE&&a.fail_waits){--a.fail_waits;SetLastError(ERROR_INVALID_HANDLE);return WAIT_FAILED;}
        return a.real.wait(h,delay,a.real.context);
    };return p;
}
std::vector<unsigned char> read(const fs::path&p){std::ifstream file(p,std::ios::binary);return {std::istreambuf_iterator<char>(file),{}};}
fs::path scope(const fs::path&root,const char*name){auto parent=root/name;fs::create_directories(parent);return parent/preparation::product_id;}
RuntimeReport frame(int key=0,bool pressed=true,bool boundary=false){
    ticks+=34;RuntimeInput input{};KeyEvent event{key,pressed};
    if(key){input.keyboard_events=&event;input.keyboard_count=1;}
    auto r=runtime_frame(input,ticks,pixels,640);++frames;
    if(r.missing_assets||(!boundary&&r.unsupported_effects))
        std::fprintf(stderr,"frame %u node %d: missing %u unsupported %u\n",frames,r.memory_state,r.missing_assets,r.unsupported_effects);
    CHECK(r.missing_assets==0);CHECK(boundary||r.unsupported_effects==0);return r;
}
void save(const char* name){
    auto path=captures/name;FILE*f=std::fopen(path.string().c_str(),"wb");CHECK(f);
    CHECK(std::fprintf(f,"P6\n640 448\n255\n")>0);
    std::vector<unsigned char> rgb;rgb.reserve(640*448*3);
    for(auto pixel:pixels){rgb.push_back(pixel>>16);rgb.push_back(pixel>>8);rgb.push_back(pixel);}
    CHECK(std::fwrite(rgb.data(),1,rgb.size(),f)==rgb.size());CHECK(std::fclose(f)==0);
}
void until_node(int node){
    for(unsigned i=0;i<180;++i){const auto p=runtime_preparation_report();if(p.active&&p.node==node)return;CHECK(!p.ready);frame();}
    CHECK(false);
}
void open_startup(preparation::Backend& backend,Clock& clock,const fs::path&dir,Audit& audit,int expected_load){
    runtime_initialize(1);ticks=0;CHECK(runtime_preparation_report().ready);
    CHECK(backend.initialize(dir.string().c_str(),audited(audit)));
    CHECK(runtime_attach_preparation(backend,timer(clock))==expected_load);
    const auto p=runtime_preparation_report();CHECK(p.attached&&!p.ready&&!p.active&&p.counter==0&&!p.session_committed);
    CHECK(runtime_storage_report().session_result==-1&&clock.calls==0);
    // A second owner / legacy early-session attachment cannot replace the real owner.
    CHECK(runtime_attach_preparation(backend,timer(clock))==-1);
    CHECK(runtime_attach_storage({},123)==-1&&runtime_preparation_report().attached);
}
void settle_prompt(const char*name){for(unsigned i=0;i<8;++i)frame();save(name);}
void reserve_to_session(const fs::path&dir){
    CHECK(runtime_preparation_report().node==61);CHECK(!fs::exists(dir/"session.id"));
    frame(KeyCross);CHECK(runtime_preparation_report().node==62&&!runtime_preparation_report().ready);
    // Draw1 already occurred in the input frame. Exactly draw5 starts real I/O.
    for(unsigned i=0;i<3;++i){frame();CHECK(!runtime_preparation_report().pending);}
    frame();CHECK(runtime_preparation_report().pending);CHECK(!fs::exists(dir/"session.id"));save("startup_preparing.ppm");
    const auto begin=GetTickCount();
    while(runtime_preparation_report().node==62){frame();Sleep(1);CHECK(GetTickCount()-begin<15000);CHECK(!runtime_preparation_report().ready);}
    CHECK(runtime_preparation_report().node==63&&!runtime_preparation_report().pending);
    CHECK(!runtime_preparation_report().session_committed&&!fs::exists(dir/"session.id"));
    CHECK(fs::file_size(dir/"pad.dat")>2800000&&fs::file_size(dir/"pad.dat")<3072000);
    CHECK(read(dir/preparation::product_id)==std::vector<unsigned char>({'1','2','3','4','5','6','7','8'}));
    CHECK(fs::file_size(dir/"icon.sys")==964&&fs::file_size(dir/"static.ico")==96408);
    CHECK(fs::file_size(dir/"game.opt")==1024&&runtime_storage_report().last_save_result==0);
}
void complete_session(Clock& clock,const fs::path&dir,const char*capture){
    // Draw0 and draw1 confirms cannot close node63. Input precedes its draw.
    frame(KeyCross);CHECK(runtime_preparation_report().active&&!runtime_preparation_report().ready);
    CHECK(clock.calls==1&&runtime_preparation_report().session_committed);
    CHECK(runtime_storage_report().session_result==0&&fs::file_size(dir/"session.id")==8);
    const auto session=read(dir/"session.id");std::uint64_t key=0;for(unsigned i=0;i<8;++i)key|=std::uint64_t(session[i])<<(8*i);
    CHECK(key>=clock.time&&key-clock.time<=0x7fffffffull);
    frame(KeyCross);CHECK(runtime_preparation_report().active&&!runtime_preparation_report().ready);
    frame(KeyStart);frame(0x84);CHECK(runtime_preparation_report().active&&!runtime_preparation_report().ready);
    settle_prompt(capture);CHECK(clock.calls==1&&read(dir/"session.id")==session);
    frame(KeyCross,false);CHECK(runtime_preparation_report().active);
    frame(KeyEnter);auto p=runtime_preparation_report();
    CHECK(!p.active&&!p.child_registered&&!p.pending&&p.ready&&p.counter==34);
    CHECK(p.copy_status==int(copy_prohibition::NativeProtection::Unsupported)&&!p.external_copy_enforced);
    CHECK(p.memory_boundary==0&&p.title_boundary==0&&p.adapter_boundary==0&&p.backend_boundary==0&&p.view_boundary==0);
    CHECK(clock.calls==1&&read(dir/"session.id")==session);
    CHECK(frame(KeyPadRight).title_selection==1);CHECK(frame(KeyPadLeft).title_selection==0);
}
void first_boot(const fs::path&root){
    auto dir=scope(root,"full");Audit audit;Clock clock;preparation::Backend backend;
    open_startup(backend,clock,dir,audit,-2);
    CHECK(!fs::exists(dir));CHECK(frame(KeyPadRight).title_selection==0);frame(KeyCross);CHECK(runtime_play_report().requests==0);
    until_node(30);CHECK(runtime_preparation_report().counter==31&&!fs::exists(dir));
    until_node(61);CHECK(clock.calls==0&&!fs::exists(dir));settle_prompt("startup_prepare_prompt.ppm");
    // Original No route shows a notice; Start/B cannot close it. A retries node30.
    frame(KeyPadRight);frame(KeyCross);CHECK(runtime_preparation_report().node==22&&!fs::exists(dir));
    frame(KeyStart);frame(0x84);CHECK(runtime_preparation_report().node==22&&!fs::exists(dir));
    frame(KeyCross);CHECK(runtime_preparation_report().node==30);until_node(61);
    reserve_to_session(dir);complete_session(clock,dir,"startup_completion.ppm");
    CHECK(runtime_detach_preparation()&&!runtime_preparation_report().attached&&!runtime_storage_report().attached);
    CHECK(!backend.services().status);CHECK(runtime_detach_preparation());

    // Retain real files across a second boot, with nondefault source-serialized options.
    options::Blob blob;auto previous=read(dir/"game.opt");CHECK(previous.size()==1024);std::memcpy(blob.bytes,previous.data(),1024);
    auto fields=options::blob_fields(blob);fields.fx_volume=.625f;fields.music_volume=.375f;fields.third_person=0;fields.pitch_axis=0;
    blob.bytes[0x200]=0xa5;options::blob_update(blob,fields);
    {std::ofstream f(dir/"game.opt",std::ios::binary);f.write(reinterpret_cast<const char*>(blob.bytes),1024);CHECK(bool(f));}
    const auto pad=read(dir/"pad.dat"),marker=read(dir/preparation::product_id),old_session=read(dir/"session.id");
    Clock second;second.time+=0x100000000ull;open_startup(backend,second,dir,audit,0);
    auto loaded=runtime_options();CHECK(loaded.fx_volume==.625f&&loaded.music_volume==.375f&&loaded.third_person==0&&loaded.pitch_axis==0);
    until_node(30);until_node(63);CHECK(second.calls==0&&read(dir/"session.id")==old_session);
    CHECK(read(dir/"pad.dat")==pad&&read(dir/preparation::product_id)==marker);
    CHECK(runtime_storage_report().last_save_result==-1); // prepared route never resaves options.
    complete_session(second,dir,"startup_prepared_completion.ppm");CHECK(read(dir/"session.id")!=old_session);
    CHECK(read(dir/"game.opt")==std::vector<unsigned char>(blob.bytes,blob.bytes+1024));
    CHECK(runtime_detach_preparation());
}
void invalid_timer(const fs::path&root){
    auto dir=scope(root,"badtime");Audit audit;Clock clock;clock.valid=false;preparation::Backend backend;
    open_startup(backend,clock,dir,audit,-2);until_node(30);until_node(61);reserve_to_session(dir);
    const unsigned before=session_opens;const unsigned char bytes[8]={1,2,3,4,5,6,7,8};
    {std::ofstream f(dir/"session.id",std::ios::binary);f.write(reinterpret_cast<const char*>(bytes),8);CHECK(bool(f));}
    frame(0,true,true);auto p=runtime_preparation_report();CHECK(p.active&&p.node==63&&!p.ready&&!p.session_committed);
    CHECK(p.adapter_boundary==int(startup_adapter::Boundary::UnsupportedTime));
    CHECK(p.memory_boundary==int(startup_memory::Boundary::UnsupportedServiceResult));
    CHECK(runtime_storage_report().session_result==-1&&clock.calls==1&&session_opens==before);
    for(unsigned i=0;i<8;++i)frame(KeyCross,true,true);
    p=runtime_preparation_report();CHECK(p.active&&!p.ready&&!p.session_committed&&p.view_boundary==0);
    CHECK(read(dir/"session.id")==std::vector<unsigned char>(bytes,bytes+8));CHECK(clock.calls==1&&session_opens==before);
    save("startup_clock_boundary.ppm");CHECK(runtime_detach_preparation());
}
void detach_pending(const fs::path&root){
    auto dir=scope(root,"detach");Audit audit;Clock clock;preparation::Backend backend;
    open_startup(backend,clock,dir,audit,-2);until_node(30);until_node(61);frame(KeyCross);
    for(unsigned i=0;i<4;++i)frame();CHECK(runtime_preparation_report().pending);
    audit.fail_waits=1;CHECK(!runtime_detach_preparation());CHECK(runtime_preparation_report().attached&&runtime_preparation_report().pending);
    audit.fail_waits=1;runtime_initialize(99);CHECK(runtime_preparation_report().attached&&runtime_preparation_report().pending);
    CHECK(runtime_preparation_report().node==62&&!runtime_preparation_report().ready);
    CHECK(runtime_detach_preparation());CHECK(!runtime_preparation_report().attached&&!backend.services().status);
    CHECK(!fs::exists(dir/preparation::product_id)&&!fs::exists(dir/"session.id"));
    CHECK(fs::file_size(dir/"pad.dat")>2800000);runtime_initialize(1);CHECK(runtime_preparation_report().ready);
}
void movie_gate(const fs::path&root){
    auto dir=scope(root,"movie");Audit audit;Clock clock;preparation::Backend backend;
    runtime_begin_startup(1,0,true);ticks=0;CHECK(backend.initialize(dir.string().c_str(),audited(audit)));
    CHECK(runtime_attach_preparation(backend,timer(clock))==-2);CHECK(!runtime_finish_movie(0));
    ticks=4967;frame(KeyStart);CHECK(runtime_advance_startup(ticks)==RuntimePhase::Legal);
    frame(KeyStart);ticks+=500;frame();CHECK(runtime_advance_startup(ticks+18)==RuntimePhase::Eula);
    frame();frame(KeyPadRight);frame(KeyCross);CHECK(runtime_advance_startup(ticks+18)==RuntimePhase::Movie);
    CHECK(runtime_preparation_report().attached&&!runtime_preparation_report().ready&&clock.calls==0&&!fs::exists(dir));
    CHECK(runtime_finish_movie(ticks+100));CHECK(!runtime_finish_movie(ticks+100));
    auto p=runtime_preparation_report();CHECK(p.attached&&!p.ready&&!p.active&&p.counter==0&&!p.session_committed);
    CHECK(frame(KeyPadRight).title_selection==0);until_node(30);CHECK(runtime_preparation_report().counter==31&&!fs::exists(dir));
    CHECK(runtime_detach_preparation());
}
int main(int argc,char**argv){
    CHECK(argc==3);fs::path root=fs::absolute(argv[1]);captures=fs::absolute(argv[2]);fs::create_directories(root);
    first_boot(root);invalid_timer(root);detach_pending(root);movie_gate(root);
    std::printf("{\"status\":\"passed\",\"checks\":%u,\"rendered_frames\":%u,\"session_write_opens\":%u,\"real_windows_storage\":true,\"full_runtime\":true,\"original_assets_rendered\":true,\"injected_test_timer\":true,\"movie_execution\":false,\"xbox_execution\":false,\"ps2_equivalence\":false}\n",checks,frames,session_opens);
}
