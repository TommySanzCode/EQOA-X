#include "runtime.hpp"
#include "renderer.hpp"
#include "startup_adapter.hpp"
#include "../../frontend_next_research/network_options/native_index/index_reader.hpp"
#include "launch.h"
#include "platform_input.hpp"
#include "movie_input.hpp"
#include "pad_icons.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <cstdio>

using namespace eqoa_frontend;
using namespace eqoa_runtime_xbox;
namespace fs=std::filesystem;
static std::uint32_t image[640*448];
static unsigned action, elapsed, frames;
extern "C" void front_action(unsigned value) { assert(!action); action=value; }
static RuntimeReport draw(unsigned held=0) {
    RuntimeInput input{};
    input.pad_read_ok=map_pad_sample(held,true,input.pad);
    auto report=runtime_frame(input,elapsed+=34,image,640);
    assert(!report.unsupported_effects&&!report.missing_assets);
    ++frames;
    std::int16_t pcm[2*1632];
    runtime_audio().render(pcm,1632);
    assert(!runtime_audio().statistics().dropped_commands);
    return report;
}
static RuntimeReport tap(unsigned button) {
    draw(button);
    return draw();
}
static void capture(const char* path) {
    for(unsigned n=0;n<10;++n)draw();
    std::ofstream out(path,std::ios::binary);
    for(auto pixel:image)for(int shift:{16,8,0})out.put(char(pixel>>shift));
    out.close();
    assert(out);
}
static void icons() {
    Renderer r(image,640);
    constexpr unsigned background=0x80303030;
    r.clear(background);
    r.xbox_button('A',3,4,0);
    for(auto px:image)assert(px==background);
    for(unsigned i:{PAD_ICON_A,PAD_ICON_B}){
        r.clear(background);
        r.xbox_button(i==PAD_ICON_A?'A':'B',3,4);
        unsigned changed=0;
        for(int y=0;y<448;++y)for(int x=0;x<640;++x){
            if(image[y*640+x]==background)continue;
            assert(x>=3&&x<20&&y>=4&&y<21);
            assert(pad_icon(i)[(y-4)*17+x-3]>>24);
            ++changed;
        }
        assert(changed>100);
    }
    r.xbox_button('A',-9,-9);
    r.xbox_button('B',636,440);
    assert(!r.missing);
}
static void opening() {
    frontiers::MovieInput skip;
    assert(skip.sample(A)==0&&skip.sample(A)==0&&skip.sample(A|Start)==Start);
    assert(skip.sample(0)==0&&skip.sample(A)==A);
    runtime_begin_startup(1,0,true);
    elapsed=1000;
    assert(draw().phase==RuntimePhase::Legal);
    capture("logo.rgb");
    elapsed=7600;draw();
    assert(runtime_advance_startup(elapsed)==RuntimePhase::Eula);
    capture("agreement.rgb");
    assert(tap(Down).eula_scroll==1&&tap(Up).eula_scroll==0);
    assert(draw().eula_selection==0&&tap(A).eula_notice);
    capture("decline.rgb");
    assert(!tap(A).eula_notice&&runtime_advance_startup(elapsed)==RuntimePhase::Eula);
}
static void title(bool first) {
    // Independent diagnostic entry. This test never moves through the agreement.
    action=elapsed=0;
    runtime_initialize(1);
    const auto root=fs::current_path();
    const auto dir=root/preparation::product_id;
    preparation::Backend storage;
    assert(storage.initialize(dir.string().c_str()));
    network_index::Reader network(root.string().c_str(),network_index::native_platform());
    assert(runtime_attach_network(network));
    startup_adapter::RuntimeServices services{};
    services.time=[](void*)->std::uint64_t{return 0xf12300000000ull+elapsed;};
    services.time_valid=[](void*){return true;};
    assert(runtime_attach_preparation(storage,services)==(first?-2:0));
    for(unsigned i=0;i<350&&!runtime_preparation_report().ready;++i){
        auto p=runtime_preparation_report();
        if(p.node==61){assert(first);capture("prepare.rgb");tap(A);}
        else if(p.node==63){capture(first?"fresh.rgb":"existing.rgb");tap(A);}
        else draw();
    }
    assert(runtime_preparation_report().ready&&runtime_preparation_report().session_committed);
    assert(!action&&runtime_audio().title_music().active);
    const auto ticks=runtime_audio().title_music().ticks;
    if(first){
        capture("play.rgb");
        assert(tap(Left).title_selection==0);
        assert(draw(Right).title_selection==1&&draw(Right).title_selection==1);
        draw();
        assert(tap(Right).title_selection==2&&tap(Right).title_selection==2);
        capture("title-options.rgb");
        assert(tap(A).options_visible);
        capture("options.rgb");
        tap(Down);tap(Down);
        assert(tap(A).options_page==2);
        tap(Down);tap(Left);tap(Down);tap(Left);tap(Down);tap(Left);
        capture("sound.rgb");
        assert(runtime_options().sound_output==0);
        assert(runtime_options().music_volume==0.9f&&runtime_options().fx_volume==0.9f);
        tap(B);tap(Down);tap(A);
        capture("save.rgb");
        tap(Left);tap(A);
        for(unsigned i=0;i<10;++i)draw();
        assert(!draw().options_visible&&runtime_storage_report().last_save_result==0);
        assert(runtime_audio().title_music().ticks>ticks);
        tap(Left);tap(Left);draw(A);
        assert(action==FRONT_PLAY&&runtime_play_report().session_result==1);
    }else{
        assert(!runtime_options().sound_output);
        assert(runtime_options().music_volume==0.9f&&runtime_options().fx_volume==0.9f);
        assert(runtime_audio().class_volume(0)==0.9f&&runtime_audio().class_volume(1)==0.9f);
        assert(tap(Right).title_selection==1);
        capture("setup.rgb");
        draw(A);assert(action==FRONT_SETUP);
    }
    assert(runtime_detach_network()&&runtime_detach_preparation());
}
int main(){
    icons();opening();title(true);title(false);
    std::printf("Opening, decline, carried input, title, Options, sound save/reload, Play and Setup OK (%u UI frames)\n",frames);
}
