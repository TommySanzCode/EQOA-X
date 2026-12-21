#pragma once
#include <cstdint>
#include "../../frontend_iteration5/native/fade.hpp"

// Research draft only. No renderer, launcher, configuration, connection, or login
// service is implemented by this header. See CONTRACT.md and source_evidence.json.
namespace eqoa_frontend { namespace network_handoff {

struct TitleExitState {
    // SETUP+0x218a0 is initialized to exactly 1 by FUN_00401000.
    int fade_pending = 1;
};
enum class FrameResult { Continue, OtherStartupBranch, SetupResult2 };

// Invoke after original UI dispatch, fade draw/update, EndScene and frame wait.
// ui_active is FUN_00406720's return, not merely a sampled button/focus cache.
// Stages 0 and 2 belong to the startup dispatcher and must not enter this branch.
inline FrameResult after_present(TitleExitState& state, bool ui_active,
                                int startup_stage, int selection, Fade& fade) {
    if (ui_active) return FrameResult::Continue;
    if (startup_stage == 0 || startup_stage == 2)
        return FrameResult::OtherStartupBranch;
    if (selection != 1) return FrameResult::Continue;
    if (state.fade_pending == 1) {
        state.fade_pending = 0;
        fade_set(fade, 1.0f, 0.5f); // FUN_00401658 -> FUN_004046c0.
        return FrameResult::Continue; // Even when value is already 1.
    }
    return fade.value == 1.0f ? FrameResult::SetupResult2 : FrameResult::Continue;
}

enum class Action {
    MissingExternalUi, CloseSetup, DownInterface, ExitConfigRpc, DestroySetup,
    ClearVram, CaptureLanguage, StopKeyboard, UnloadRels, FreeLauncher,
    TransferToExternalUi, ServiceFailure, ExternalLaunchReturned
};

struct LaunchArguments {
    // BOOT 0x15a548 is preserved as source identity, never an Xbox launch path.
    const char* original_program = "cdrom0:\\NTGUI2.ELF;1";
    const char* language_key = "language";
    char language_decimal[4] = {};
    unsigned argc = 2;
};

// An ordering protocol for future real adapters, not simulated services. The
// adapter must explicitly acknowledge each completed operation. The entire real
// external UI must be available before destructive cleanup starts; this preflight
// and failure containment are port guards, not invented PS2 screen transitions.
// A successful LoadExecPS2-style transfer cannot return. No "success" terminal
// state exists, and no acknowledgements are issued automatically.
class Handoff {
    Action action_;
    bool interface_was_up_;
    Action failed_action_ = Action::MissingExternalUi;
    LaunchArguments arguments_;
public:
    Handoff(bool actual_external_ui_available, bool interface_was_up)
        : action_(actual_external_ui_available ? Action::CloseSetup : Action::MissingExternalUi),
          interface_was_up_(interface_was_up) {}
    Action action() const { return action_; }
    Action failed_action() const { return failed_action_; }
    const LaunchArguments& arguments() const { return arguments_; }

    // Capture after SETUP destruction and ClearVRAM, before SUPPORT is unloaded.
    // Source uses unsigned byte GameOptions+0x96 formatted with "%d"; no invented
    // enum restriction and no pointer into the soon-to-be-freed module is retained.
    bool capture_language(std::uint8_t value) {
        if (action_ != Action::CaptureLanguage) return false;
        unsigned v=value; unsigned n=0;
        if (v >= 100) { arguments_.language_decimal[n++]=char('0'+v/100); v%=100; }
        if (value >= 10) { arguments_.language_decimal[n++]=char('0'+v/10); v%=10; }
        arguments_.language_decimal[n++]=char('0'+v);
        arguments_.language_decimal[n]='\0';
        action_=Action::StopKeyboard;
        return true;
    }
    bool acknowledge(Action completed, bool actually_completed) {
        if (completed != action_) return false;
        switch(action_) {
        case Action::MissingExternalUi: case Action::ServiceFailure:
        case Action::ExternalLaunchReturned: case Action::CaptureLanguage:
        case Action::TransferToExternalUi: return false;
        default: break;
        }
        if (!actually_completed) {
            failed_action_=action_; action_=Action::ServiceFailure; return true;
        }
        switch(action_) {
        case Action::CloseSetup: action_=interface_was_up_ ? Action::DownInterface : Action::ExitConfigRpc; break;
        case Action::DownInterface: action_=Action::ExitConfigRpc; break;
        case Action::ExitConfigRpc: action_=Action::DestroySetup; break;
        case Action::DestroySetup: action_=Action::ClearVram; break;
        case Action::ClearVram: action_=Action::CaptureLanguage; break;
        case Action::StopKeyboard: action_=Action::UnloadRels; break;
        case Action::UnloadRels: action_=Action::FreeLauncher; break;
        case Action::FreeLauncher: action_=Action::TransferToExternalUi; break;
        default: return false;
        }
        return true;
    }
    bool external_launch_returned() {
        if (action_ != Action::TransferToExternalUi) return false;
        failed_action_=action_; action_=Action::ExternalLaunchReturned; return true;
    }
};
}}
