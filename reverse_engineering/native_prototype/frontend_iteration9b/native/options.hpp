#ifndef EQOA_FRONTEND_OPTIONS_HPP
#define EQOA_FRONTEND_OPTIONS_HPP
#include <cstdint>

namespace eqoa_frontend { namespace options {

// The original byte identities/inversions are retained rather than normalized
// to a new settings model. Valid menu input uses the source's 0/1 option domain.
struct GameOptions {
    std::uint8_t battle_music, sound_output, third_person, pitch_axis;
    float fx_volume, music_volume;
    std::uint8_t soft_keyboard, damage_disabled, faction_disabled, loot_disabled;
    std::uint8_t auto_attack, vibration;
};
// Original fallback defaults, versus the constructor's explicit music=0 override.
// Neither function loads a user's existing saved options or establishes storage
// readiness. Original BOOT main supplies feature_flags=0x300 for Frontiers.
GameOptions source_defaults(std::uint32_t feature_flags);
GameOptions source_constructor_defaults(std::uint32_t feature_flags);
enum class Window { Main, Child, Status, Confirmation };
enum class Origin { Other, Memory, Confirmation };
enum class EffectKind {
    Sound, ResetPulse, CloseWindow, InitWindow, OpenWindow, SetTitle,
    OptionsVisible, ConfirmationVisible, ConfigureConfirmation,
    FocusOptions, FocusConfirmation, FocusParent, FocusMemorySender,
    SetClassVolume, SetOutputMode, BattlePlay, BattleStop, BattleStopNow,
    BattleProcess, BattleUnload, MemoryError, MemoryErrorMode,
    AddMemoryChild, RemoveMemoryChild, Begin2D, End2D
};
struct Effect {
    EffectKind kind;
    Window window;
    int a,b,c,d;
    float value;
    Effect(EffectKind k, Window w=Window::Main, int aa=0, int bb=0,
           int cc=0, int dd=0, float v=0)
        :kind(k),window(w),a(aa),b(bb),c(cc),d(dd),value(v) {}
};
enum class DrawKind { Window, TextBox, Text, TickRight, Frame, HorizontalScroll };
enum class RichText { None, SelectedArrows, SelectCancelFooter, BackFooter, ErrorParagraphs };
struct DrawCommand {
    DrawKind kind;
    Window window;
    int x,row,width,lines,word_id,second_word_id;
    std::uint32_t flags;
    bool selected;
    RichText rich;
    float value;
    // TextBox/Text use the original VIUICOLOR overload:0 at window+0x130
    // (black),1 at window+0x140 (dark blue). TickRight uses selected as its
    // original boolean pulse argument instead, so this accessor is text-only.
    int original_text_color_index() const { return selected?1:0; }
};
struct Callbacks {
    void (*effect)(const Effect&,void*);
    void (*draw)(const DrawCommand&,void*);
    int (*memory_status)(void*); // Original success ==0.
    int (*same_session)(void*);  // Original success ==1.
    int (*save)(const GameOptions&,void*); // Original success >=0.
    void* context;
};
struct State {
    int tab,root_selection,row,edit_code;
    bool visible,waiting_memory,save_failed,confirmation_visible;
    int save_draws,confirmation_selection;
    bool memory_child;
    // Main VIUIWindow center. The renderer supplies its actual initialized
    // center; no coordinate interpolation is presumed by this helper.
    int center_x,center_y;
    GameOptions snapshot;
    std::uint8_t faction_on,loot_on,auto_attack,vibration;
    State();
};

// No caller function silently supplies storage success or an audio engine.
// Effects/focus callbacks are synchronous; focus changes must call the matching
// focus_enter/focus_leave/confirmation_focus hooks before subsequent key edges.
// All entry points require effect; frame/draw_confirmation also require draw.
// frame returns false BEFORE changing state if a save is due and its required
// storage callbacks are absent. This is an authored unsupported-boundary guard.
bool focus_enter(State&,GameOptions&,Origin,const Callbacks&);
bool focus_leave(Origin destination,const Callbacks&);
bool key_down(State&,GameOptions&,std::uint32_t feature_flags,int key,const Callbacks&);
bool confirmation_focus(State&,const Callbacks&);
bool confirmation_key_down(State&,GameOptions&,int key,const Callbacks&);
bool frame(State&,GameOptions&,std::uint32_t feature_flags,bool focused,
           int current_battle_track,const Callbacks&);
bool draw_confirmation(const State&,const Callbacks&);
bool memory_created(State&,const Callbacks&);
bool memory_child_recorded(State&);
bool memory_focus_sender(const Callbacks&);
bool memory_complete(State&,int original_result,const Callbacks&);

} }
#endif
