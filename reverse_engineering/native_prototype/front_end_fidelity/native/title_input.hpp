#ifndef EQOA_FRONTEND_TITLE_INPUT_HPP
#define EQOA_FRONTEND_TITLE_INPUT_HPP

#include <cstdint>
#include <cstring>

namespace eqoa_frontend {

// SETUP REL+0x14e38: these are original console key identities, not Xbox codes.
enum OriginalTitleKey {
    KeyEnter = 0x0d,
    KeyLeft = 0x11,
    KeyRight = 0x12,
    KeyCross = 0x86,
    KeyPadLeft = 0x88,
    KeyPadRight = 0x89,
    KeyStart = 0x90
};

struct TitleInputState {
    int selection;
    bool ready;
    TitleInputState() : selection(0), ready(false) {}
};

enum class InputFocus { None, Title, Other };

struct KeyEvent {
    int key;
    bool pressed;
    KeyEvent(int key_value = 0, bool is_pressed = false)
        : key(key_value), pressed(is_pressed) {}
};

enum class TitleEffectKind {
    ResetTickPulse,
    Sound,
    PlayGate,
    FocusNone,
    OptionsVisible,
    FocusOptions
};

struct TitleEffect {
    TitleEffectKind kind;
    int value;
    TitleEffect(TitleEffectKind effect_kind, int effect_value = 0)
        : kind(effect_kind), value(effect_value) {}
};

// SETUP stores the whole 0x54-byte VIConsolePad image, including its header.
// Only the20 float components affect event generation. Original REL+0x66d0
// zeroes the image on manager initialization. A failed read never replaces it.
struct OriginalPadSample {
    std::uint32_t header;
    float component[20];
    OriginalPadSample() : header(0), component() {}
};
static_assert(sizeof(float) == 4, "Original pad components require binary32 storage");
static_assert(sizeof(OriginalPadSample) == 0x54, "Original pad image must be 0x54 bytes");

struct PadEdgeCache {
    OriginalPadSample previous;
};

// Caller precondition: selection is one of 0(Play),1(Network Setup),2(Options).
// ready is supplied by the real startup/memory-card state, never a timer here.
// Every callback is synchronous: it may change focus before the next pad edge.
// PlayGate must invoke the actual gate or report an unsupported boundary; this
// helper supplies no memory-card, network, login or Options implementation.
template<class Host>
inline void title_key_down(TitleInputState& state, int key, Host& host) {
    if (key == KeyRight || key == KeyPadRight) {
        if (!state.ready || state.selection > 1) return;
        ++state.selection;
        host.effect(TitleEffect(TitleEffectKind::ResetTickPulse));
        host.effect(TitleEffect(TitleEffectKind::Sound, 11));
    } else if (key == KeyLeft || key == KeyPadLeft) {
        if (!state.ready || state.selection < 1) return;
        --state.selection;
        host.effect(TitleEffect(TitleEffectKind::ResetTickPulse));
        host.effect(TitleEffect(TitleEffectKind::Sound, 11));
    } else if ((key == KeyEnter || key == KeyCross) && state.ready) {
        if (state.selection == 1) {
            host.effect(TitleEffect(TitleEffectKind::Sound, 13));
            host.effect(TitleEffect(TitleEffectKind::FocusNone));
        } else if (state.selection == 0) {
            host.effect(TitleEffect(TitleEffectKind::Sound, 15));
            host.effect(TitleEffect(TitleEffectKind::PlayGate));
        } else if (state.selection == 2) {
            host.effect(TitleEffect(TitleEffectKind::OptionsVisible, 1));
            host.effect(TitleEffect(TitleEffectKind::FocusOptions));
            host.effect(TitleEffect(TitleEffectKind::Sound, 15));
        }
    }
}

// The original splash key-up callback (REL+0x14fd0) is empty.
template<class Host>
inline void deliver_title_input(TitleInputState& state, const KeyEvent& event, Host& host) {
    const InputFocus focus = host.focus();
    if (focus == InputFocus::Title) {
        if (event.pressed) title_key_down(state, event.key, host);
    } else if (focus == InputFocus::Other) {
        host.other_key_event(event);
    }
}

// Port of input-only portion of SETUP REL+0x6720. The caller retains the source
// frame's subsequent visible-root draw. Host requirements:
//   InputFocus focus();
//   int read_keyboard(KeyEvent&); //1 means one event; absence/failure !=1
//   bool read_pad(OriginalPadSample&); //false for absent/failed read
//   void effect(const TitleEffect&); void other_key_event(const KeyEvent&);
// Focus effects must perform the real SetFocus operation synchronously, including
// its callbacks. Mapping original Cross to Xbox A belongs in the platform adapter.
template<class Host>
inline bool dispatch_title_input(TitleInputState& state, PadEdgeCache& cache, Host& host) {
    if (host.focus() != InputFocus::None) {
        KeyEvent keyboard;
        if (host.read_keyboard(keyboard) == 1) deliver_title_input(state, keyboard, host);

        OriginalPadSample sample;
        if (host.read_pad(sample)) {
            // Original scanning order: axes0..3; Triangle,Square,Cross,Circle;
            // Left,Right,Up,Down; L1,L2,R1,R2; Start,Select,L3,R3.
            // A changed nonzero magnitude is not another press. Both signed
            // zeros count as released. There is no repeat or diagonal filtering.
            for (int i = 0; i < 20; ++i) {
                const bool was_pressed = cache.previous.component[i] != 0.0f;
                const bool pressed = sample.component[i] != 0.0f;
                if (was_pressed != pressed)
                    deliver_title_input(state, KeyEvent(0x80 + i, pressed), host);
            }
            std::memcpy(&cache.previous, &sample, sizeof(sample));
        }
    }
    return host.focus() != InputFocus::None;
}

} // namespace eqoa_frontend
#endif
