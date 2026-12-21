#include "audio_output.hpp"
#include "audio_completion.hpp"
#include <SDL.h>
#include <limits>

namespace eqoa_runtime_xbox {
namespace {
SDL_AudioDeviceID device=0;
AudioStatus status;
constexpr std::uint32_t bytes_per_frame=4;
constexpr std::uint32_t fence_required=4;
static_assert(sizeof(std::int16_t)==2,"PCM sample size");
AudioResult silence_fence(std::uint32_t timeout_ms){
    SDL_PauseAudioDevice(device,1);status.paused=true;
    SDL_ClearQueuedAudio(device);
    status.silence_fenced=false;status.fence_completions=0;status.fence_elapsed_ms=0;
    status.fence_analog_descriptors=status.fence_digital_descriptors=0;
    audio_completion::Snapshot first{},current{};
    if(!audio_completion::read(first))return status.fence_result=AudioResult::CompletionUnavailable;
    auto previous=first;
    const auto start=SDL_GetTicks();
    for(;;){
        if(!audio_completion::read(current))return status.fence_result=AudioResult::CompletionUnavailable;
        status.hardware_completions=current.callbacks;status.fence_completions=current.callbacks-first.callbacks;
        status.fence_analog_descriptors+=(current.analog-previous.analog)&31u;
        status.fence_digital_descriptors+=(current.digital-previous.digital)&31u;
        previous=current;
        status.fence_elapsed_ms=SDL_GetTicks()-start;
        if(status.fence_completions>=fence_required&&status.fence_analog_descriptors>=3&&
           (!(EQOA_AUDIO_OUTPUT_MASK&2u)||status.fence_digital_descriptors>=3)){
            status.silence_fenced=true;return status.fence_result=AudioResult::Ok;
        }
        if(status.fence_elapsed_ms>=timeout_ms)return status.fence_result=AudioResult::FenceTimeout;
        SDL_Delay(1);
    }
}
AudioResult quarantine(AudioResult reason){
    if(device){
        // Installed SDL can leave queued_bytes inconsistent after allocation
        // failure. Pause/clear and fence it, but never submit to that queue again.
        silence_fence(500);
    }
    status.open=false;status.paused=true;status.faulted=true;
    status.software_queued_frames=0;return reason;
}
}
AudioResult audio_output_open(std::uint32_t capacity){
    if(status.faulted)return AudioResult::DeviceFaulted;
    if(status.open)return AudioResult::AlreadyOpen;
    if(!capacity||capacity>std::numeric_limits<std::uint32_t>::max()/bytes_per_frame)
        return AudioResult::InvalidArgument;
    if(!device){
        if(SDL_InitSubSystem(SDL_INIT_AUDIO)!=0){status.faulted=true;return AudioResult::InitializationFailed;}
        SDL_AudioSpec requested{},obtained{};
        requested.freq=audio_rate;requested.format=AUDIO_S16LSB;requested.channels=audio_channels;
        requested.samples=audio_backend_frames;requested.callback=nullptr;
        device=SDL_OpenAudioDevice(nullptr,0,&requested,&obtained,0);
        if(!device){status.faulted=true;return AudioResult::OpenFailed;}
        status.physical_open=true;
        SDL_PauseAudioDevice(device,1);
        if(!audio_completion::attach())return quarantine(AudioResult::CompletionUnavailable);
        if(obtained.freq!=int(audio_rate)||obtained.format!=AUDIO_S16LSB||
           obtained.channels!=audio_channels||obtained.samples!=audio_backend_frames)
            return quarantine(AudioResult::FormatMismatch);
    }
    status.open=true;status.paused=true;status.queue_capacity_frames=capacity;
    status.submitted_frames=0;status.software_queued_frames=0;
    return AudioResult::Ok;
}
AudioResult audio_output_queue(const std::int16_t* stereo,std::uint32_t frames){
    if(status.faulted)return AudioResult::DeviceFaulted;
    if(!status.open)return AudioResult::NotOpen;
    if((!stereo&&frames)||frames>std::numeric_limits<std::uint32_t>::max()/bytes_per_frame)
        return AudioResult::InvalidArgument;
    if(!frames)return AudioResult::Ok;
    const auto pending=SDL_GetQueuedAudioSize(device)/bytes_per_frame;
    if(pending>status.queue_capacity_frames||frames>status.queue_capacity_frames-pending)return AudioResult::QueueFull;
    if(SDL_QueueAudio(device,stereo,frames*bytes_per_frame)!=0)return quarantine(AudioResult::QueueFailed);
    status.submitted_frames+=frames;return AudioResult::Ok;
}
AudioResult audio_output_pause(bool paused){
    if(status.faulted)return AudioResult::DeviceFaulted;
    if(!status.open)return AudioResult::NotOpen;
    SDL_PauseAudioDevice(device,paused?1:0);status.paused=paused;
    if(!paused)status.silence_fenced=false;
    return AudioResult::Ok;
}
AudioResult audio_output_clear(){
    if(status.faulted)return AudioResult::DeviceFaulted;
    if(!status.open)return AudioResult::NotOpen;
    SDL_ClearQueuedAudio(device);return AudioResult::Ok;
}
AudioStatus audio_output_status(){
    AudioStatus result=status;
    if(device&&!status.faulted){
        result.software_queued_frames=status.open?SDL_GetQueuedAudioSize(device)/bytes_per_frame:0;
        audio_completion::Snapshot count{};if(audio_completion::read(count))result.hardware_completions=count.callbacks;
    }
    return result;
}
AudioResult audio_output_close(std::uint32_t timeout_ms){
    if(!device)return AudioResult::Ok;
    if(status.faulted)return AudioResult::DeviceFaulted;
    if(!status.open)return AudioResult::Ok;
    if(!timeout_ms||timeout_ms>5000)return AudioResult::InvalidArgument;
    const auto result=silence_fence(timeout_ms);
    status.open=false;status.queue_capacity_frames=0;status.submitted_frames=0;status.software_queued_frames=0;
    if(result!=AudioResult::Ok)status.faulted=true;
    return result;
}
const char* audio_result_name(AudioResult result){
    switch(result){
    case AudioResult::Ok:return "ok";
    case AudioResult::AlreadyOpen:return "already open";
    case AudioResult::NotOpen:return "not open";
    case AudioResult::InvalidArgument:return "invalid argument";
    case AudioResult::QueueFull:return "software queue capacity reached";
    case AudioResult::InitializationFailed:return "SDL audio initialization failed";
    case AudioResult::OpenFailed:return "SDL audio open failed";
    case AudioResult::FormatMismatch:return "SDL audio format mismatch";
    case AudioResult::QueueFailed:return "SDL audio queue failed; retained device quarantined";
    case AudioResult::CompletionUnavailable:return "hardware completion observer unavailable";
    case AudioResult::FenceTimeout:return "hardware silence fence timed out";
    case AudioResult::DeviceFaulted:return "retained audio device quarantined";
    }
    return "unknown audio result";
}
}
