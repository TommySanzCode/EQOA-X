#pragma once
#include <windows.h>
#include <hal/audio.h>
#include <cstdint>
#include "audio_backend_mode.h"

// Exported by the already linked nxdk HAL. No SDK source is changed.
extern "C" AC97_DEVICE ac97Device;
namespace eqoa_runtime_xbox { namespace audio_completion {
namespace {
XAudioCallback original_callback=nullptr;
void* original_data=nullptr;
volatile LONG completions=0;
bool attached=false;
struct Guard {
    KIRQL previous;
    Guard():previous(KeRaiseIrqlToDpcLevel()){}
    ~Guard(){KfLowerIrql(previous);}
};
void observe(void* device,void*){
    // DPC context: no allocation, blocking, logging or floating point.
    original_callback(device,original_data);
    InterlockedIncrement(&completions);
}
}
inline bool attach(){
    Guard guard;
    if(EqoaAudioOutputMask()!=EQOA_AUDIO_OUTPUT_MASK||EqoaAudioFaulted())return false;
    if(attached)return ac97Device.callback==observe&&ac97Device.callbackData==original_data;
    if(!ac97Device.callback||!ac97Device.callbackData)return false;
    original_callback=ac97Device.callback;original_data=ac97Device.callbackData;
    completions=0;ac97Device.callback=observe;attached=true;
    return true;
}
struct Snapshot {std::uint32_t callbacks;unsigned analog,digital;};
inline bool read(Snapshot& value){
    Guard guard;
    if(EqoaAudioOutputMask()!=EQOA_AUDIO_OUTPUT_MASK||EqoaAudioFaulted())return false;
    if(!attached||ac97Device.callback!=observe||ac97Device.callbackData!=original_data||!ac97Device.mmio)return false;
    value.callbacks=static_cast<std::uint32_t>(InterlockedCompareExchange(&completions,0,0));
    // Current Index Value for analog and S/PDIF, independently. These offsets
    // are used by the installed HAL's AC97 status diagnostics. No MMIO writes.
    value.analog=ac97Device.mmio[0x114/4]&31u;
    value.digital=ac97Device.mmio[0x174/4]&31u;
    return true;
}
}}
