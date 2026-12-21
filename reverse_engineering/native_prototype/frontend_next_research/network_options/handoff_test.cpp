#include "network_handoff.hpp"
#include "../../front_end_fidelity/native/title_input.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
using namespace eqoa_frontend;
using namespace eqoa_frontend::network_handoff;
static unsigned checks=0;
#define CHECK(x) do { ++checks; if(!(x)){std::fprintf(stderr,"line %d: %s\n",__LINE__,#x);std::exit(1);} } while(0)
struct Host {
    InputFocus focus_=InputFocus::Title;
    std::vector<TitleEffect> events;
    InputFocus focus(){return focus_;}
    void effect(const TitleEffect& e){events.push_back(e);if(e.kind==TitleEffectKind::FocusNone)focus_=InputFocus::None;}
    void other_key_event(const KeyEvent&){}
};
static void input_and_fade() {
    TitleInputState title; title.ready=true; Host host;
    deliver_title_input(title,{KeyPadRight,true},host);
    CHECK(title.selection==1);CHECK(host.events.size()==2);
    CHECK(host.events[0].kind==TitleEffectKind::ResetTickPulse);
    CHECK(host.events[1].kind==TitleEffectKind::Sound && host.events[1].value==11);
    host.events.clear();deliver_title_input(title,{KeyCross,true},host);
    CHECK(host.events.size()==2);CHECK(host.events[0].kind==TitleEffectKind::Sound && host.events[0].value==13);
    CHECK(host.events[1].kind==TitleEffectKind::FocusNone);CHECK(host.focus()==InputFocus::None);
    // Same pad event batch cannot move the selection after synchronous focus loss.
    deliver_title_input(title,{KeyPadRight,true},host);CHECK(title.selection==1);
    Fade fade;fade_initialize(fade,0.0f,1000);TitleExitState exit;
    CHECK(after_present(exit,true,3,1,fade)==FrameResult::Continue);CHECK(exit.fade_pending==1);
    CHECK(after_present(exit,false,0,1,fade)==FrameResult::OtherStartupBranch);
    CHECK(after_present(exit,false,2,1,fade)==FrameResult::OtherStartupBranch);CHECK(exit.fade_pending==1);
    CHECK(after_present(exit,false,3,0,fade)==FrameResult::Continue);CHECK(exit.fade_pending==1);
    CHECK(after_present(exit,false,3,1,fade)==FrameResult::Continue);
    CHECK(exit.fade_pending==0 && fade.target==1.0f && fade.rate==2.0f && fade.value==0.0f);
    fade_advance(fade,1250);CHECK(fade.value==0.5f);
    CHECK(after_present(exit,false,3,1,fade)==FrameResult::Continue);CHECK(fade.rate==2.0f);
    fade_advance(fade,1499);CHECK(fade.value<1.0f);
    CHECK(after_present(exit,false,3,1,fade)==FrameResult::Continue);
    fade_advance(fade,1700);CHECK(fade.value==1.0f);
    CHECK(after_present(exit,false,3,1,fade)==FrameResult::SetupResult2);
    // Source compares exactly, rather than epsilon, elapsed-time, or >= tests.
    for(float value:{std::nextafter(1.0f,0.0f),std::nextafter(1.0f,2.0f),NAN}) {
        fade.value=value;CHECK(after_present(exit,false,3,1,fade)==FrameResult::Continue);
    }
    fade.value=1;exit.fade_pending=1;
    CHECK(after_present(exit,false,3,1,fade)==FrameResult::Continue);
    CHECK(after_present(exit,false,3,1,fade)==FrameResult::SetupResult2);
    // Unready and unsupported confirm keys do not release focus.
    for(int key:{int(KeyCross),int(KeyEnter),int(KeyStart),0x87}) {
        TitleInputState unready;unready.selection=1;Host h;
        deliver_title_input(unready,{key,true},h);CHECK(h.events.empty());
    }
}
static std::vector<Action> expected(bool up) {
    std::vector<Action> a={Action::CloseSetup};
    if(up)a.push_back(Action::DownInterface);
    for(Action step:{Action::ExitConfigRpc,Action::DestroySetup,Action::ClearVram,
        Action::CaptureLanguage,Action::StopKeyboard,Action::UnloadRels,Action::FreeLauncher,
        Action::TransferToExternalUi})a.push_back(step);
    return a;
}
static void ownership() {
    Handoff missing(false,true);CHECK(missing.action()==Action::MissingExternalUi);
    CHECK(!missing.acknowledge(Action::MissingExternalUi,true));CHECK(!missing.capture_language(1));
    CHECK(!missing.external_launch_returned());CHECK(missing.action()==Action::MissingExternalUi);
    // Both interface branches and all original unsigned language-byte values.
    for(bool up:{false,true})for(unsigned language=0;language<256;++language) {
        Handoff h(true,up);const auto trace=expected(up);
        for(Action action:trace) {
            CHECK(h.action()==action);
            CHECK(!h.acknowledge(Action::MissingExternalUi,true));
            if(action==Action::CaptureLanguage) {
                CHECK(!h.acknowledge(action,true));CHECK(h.capture_language(std::uint8_t(language)));
            } else if(action==Action::TransferToExternalUi) {
                CHECK(std::string(h.arguments().language_decimal)==std::to_string(language));
                CHECK(std::strcmp(h.arguments().language_key,"language")==0);
                CHECK(std::strcmp(h.arguments().original_program,"cdrom0:\\NTGUI2.ELF;1")==0);
                CHECK(h.arguments().argc==2);CHECK(!h.acknowledge(action,true));
                CHECK(h.external_launch_returned());CHECK(h.action()==Action::ExternalLaunchReturned);
                CHECK(!h.external_launch_returned());
            } else CHECK(h.acknowledge(action,true));
        }
    }
    // Every releasable ownership stage fails closed; no launch, retry or fallback
    // is issued after partial cleanup. Out-of-order acknowledgement is inert.
    for(bool up:{false,true})for(Action failure:expected(up)) {
        if(failure==Action::CaptureLanguage || failure==Action::TransferToExternalUi)continue;
        Handoff h(true,up);
        while(h.action()!=failure) {
            if(h.action()==Action::CaptureLanguage)CHECK(h.capture_language(3));
            else CHECK(h.acknowledge(h.action(),true));
        }
        CHECK(h.acknowledge(failure,false));CHECK(h.action()==Action::ServiceFailure);
        CHECK(h.failed_action()==failure);CHECK(!h.acknowledge(failure,true));
        CHECK(!h.capture_language(7));CHECK(!h.external_launch_returned());
    }
}
int main(){input_and_fade();ownership();std::printf("{\"checks\":%u,\"passed\":true}\n",checks);}
