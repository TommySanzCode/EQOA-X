#pragma once
#include <cstddef>
#include <cstdint>
#include "ui_music.hpp"
namespace eqoa_frontend { namespace battle_stream {class Player;} }
namespace eqoa_frontend { namespace ui_audio {
// Original game command/voice policy + explicitly scoped SPU2 reference model.
// No heap ownership or mutable external pointers: Mixer can be copied before
// rendering and committed only after the platform accepts that PCM buffer.
struct Resource { uint32_t id; const uint8_t* bytes; size_t byte_count; float ui_gain; };
const Resource* resource(uint32_t id);
struct AdpcmHistory { int32_t recent, older; };
bool decode_block(const uint8_t* bytes, AdpcmHistory& history, int16_t* samples28);
struct Command { uint32_t id, count, words[9]; };
enum class CommandResult {Done,Pending,Failed};
// Borrowed only during control-thread calls; never retained in copied PCM state.
struct StreamServices {
    void(*process)(void*)=nullptr;
    CommandResult(*command)(const Command&,bool blocking,bool first,void*)=nullptr;
    bool(*file_open)(void*)=nullptr;
    void*context=nullptr;
};
struct TransportView {bool busy,faulted,reported_bgm;unsigned commands,cursor;std::uint64_t batches,busy_flushes;};
struct Statistics { uint64_t rendered_frames, queued_commands, dropped_commands, steals; };
struct PlaybackView { bool allocated, audible; int32_t handle; uint32_t effect_id, channel; uint16_t pitch,left,right; int32_t envelope; uint32_t source_block, fifo_read, fifo_write; };
class Mixer {
public:
    Mixer();
    void reset();
    int32_t play(uint32_t effect_id); // Returns playback handle or-1 for unsupported ID.
    int32_t start_title_music(); // Original splash_screen: repeat1,priority0,class0.
    void stop_title_music();
    const Music& title_music()const{return music_;}
    bool set_class_volume(unsigned sound_class,float value); // Finite0..1 bounded API.
    float class_volume(unsigned sound_class)const{return sound_class<2?class_volume_[sound_class]:0;}
    // Source mode0 sends pan0 to both driver routes. For XM this is an offset,
    // not a centered stereo mix; the original asymmetry is retained.
    void set_output_mode(int mode);
    void stop(int32_t handle);
    void process(const StreamServices* stream=nullptr); // Original sound-device frame, before Options draw.
    bool queue_stream(const Command&); // Same original128-word admission as UI/XM.
    int send(bool blocking,const StreamServices&); // Busy retains the next batch;0admitted,-1busy,-2empty,-3native boundary.
    bool service(const StreamServices&,bool blocking=false); // Control-thread only; never called from render.
    TransportView transport()const;
    void cancel_transport(); // Native teardown after external I/O joins; abandon queued/unexecuted work.
    void render(int16_t* stereo,size_t frames,battle_stream::Player* battle=nullptr); //48000Hz; caller-owned speculative states only.
    Statistics statistics()const{return stats_;}
    size_t queued_commands()const{return command_count_;}
    const Command& queued_command(size_t index)const{return commands_[index];}
    PlaybackView playback(unsigned slot)const;
    unsigned allocated_voices()const;
private:
    struct Playback {bool allocated,music;int32_t handle;uint32_t effect,channel,born,priority;uint64_t order,mask;float volume;};
    struct Voice {
        const Resource* sample;bool key_on,key_off;uint16_t pitch,left,right;
        uint32_t phase,env_counter;int32_t envelope;uint32_t fraction,read,write;
        uint32_t block,offset,loop_block;bool decoded;uint8_t flags;AdpcmHistory history;
        int16_t decoded28[28];int32_t fifo[32];
    };
    Playback slots_[46];Voice voices_[46];Command commands_[64];
    unsigned command_count_,command_words_;uint32_t serial_,frame_;uint64_t order_,reported_mask_;
    float class_volume_[2];int output_mode_;Statistics stats_;
    Music music_;uint32_t music_channels_[9];int32_t music_handle_;bool reported_music_;
    Command submitted_[64];unsigned submitted_count_,submitted_cursor_;
    bool submitted_started_,transport_fault_,reported_bgm_;
    std::uint64_t batches_,busy_flushes_;
    int allocate(unsigned channels,unsigned priority,uint32_t id,bool music);
    void render_all(int16_t* stereo,size_t frames,battle_stream::Player* battle);
    void music_timer();
    bool queue(const Command& c);void volume_command(Playback& p);void execute(const Command& c);
    void capture_status(bool bgm);
    void stop_slot(unsigned index);int32_t voice_sample(Voice& v);void envelope_tick(Voice& v);
};
}}
