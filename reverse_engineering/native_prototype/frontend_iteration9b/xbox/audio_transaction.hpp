#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa_runtime_xbox {
// Candidates are caller-owned static storage, avoiding large stack frames.
// Queue may accept/reject PCM but must not run Driver/control services. Both
// value states commit together only after the queue reports actual acceptance.
template<class Mixer,class Player,class Queue,class Result>
Result audio_transaction(Mixer&live_mixer,Player&live_player,Mixer&candidate_mixer,
    Player&candidate_player,std::int16_t*pcm,std::size_t frames,Queue queue,Result accepted){
    candidate_mixer=live_mixer;
    candidate_player=live_player;
    candidate_mixer.render(pcm,frames,&candidate_player);
    const Result result=queue(pcm,frames);
    if(result==accepted){live_mixer=candidate_mixer;live_player=candidate_player;}
    return result;
}
}
