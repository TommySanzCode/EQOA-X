#pragma once
#include "eqoa_skin.h"
#include <cstring>

// Share only exact samples and finished model-space transforms in the
// current frame. The actor pool pins active players. Sounds, animation
// state, motion, bone cutoffs and event delivery remain per instance.
namespace skinning {
// Identical town NPCs often enter together and remain in the same idle
// cycle. Cache the input to track sampling for that frame only. The actual
// local transforms already live in an actor slot pinned until reset().
struct Sampling {
    struct Entry {
        const void *model;
        const EqoaPlayer *owner;
        int count,lod,clip[2];
        EqoaTiming before[2];
    };
    Entry rows[16];
    unsigned valid=0;
    void reset(){valid=0;}
    int process(const void *model,unsigned key,EqoaPlayer &p,int lod){
        const unsigned index=(key*2654435761u)>>28,bit=1u<<index;
        Entry &r=rows[index];
        // A second update can change the producer, even if playback
        // already ran through an action hook at this timestamp.
        if((valid&bit)&&r.owner==&p)valid&=~bit;
        if(p.processed==p.now||p.count<1||p.count>2)return eqoa_process_plays(&p,lod);
        bool match=(valid&bit)&&r.model==model&&r.count==p.count&&r.lod==lod&&r.owner->now==p.now;
        static const int32_t zero[EQOA_BONES]={};
        for(int i=0;i<p.count;i++){
            const EqoaPlay &a=p.plays[p.order[i]];
            // Frozen tracks and transitions consume actor-specific history.
            if(a.time.blend||std::memcmp(a.freeze,zero,a.clip->track_count*sizeof(int32_t)))
                return eqoa_process_plays(&p,lod);
            if(match&&(a.clip-p.clips!=r.clip[i]||std::memcmp(&a.time,r.before+i,sizeof a.time)))match=false;
        }
        if(!match){
            valid&=~bit;
            r.model=model;r.owner=&p;r.count=p.count;r.lod=lod;
            for(int i=0;i<p.count;i++){
                const EqoaPlay &a=p.plays[p.order[i]];
                r.clip[i]=int(a.clip-p.clips);r.before[i]=a.time;
            }
            if(eqoa_process_plays(&p,lod))return -1;
            valid|=bit;
            return 0;
        }
        // Keep the reconstructed marker, clock and mode updates per
        // instance. Only copy bones written by the exact ordered clips.
        // A partial clip must leave all other local transforms untouched.
        p.processed=p.now;
        for(int i=0;i<p.count;i++){
            const int id=p.order[i];
            EqoaPlay &a=p.plays[id];
            if(eqoa_advance(&a.time,a.clip,p.now,p.sprite,p.trigger_times))return -1;
            p.modes[id]=a.time.mode;
            for(int j=0;j<a.clip->track_count;j++){
                const int bone=a.clip->tracks[j].bone;
                if(bone>=0)p.bones[bone].local=r.owner->bones[bone].local;
            }
        }
        return 0;
    }
};
struct Frame {
    Sampling samples;
    struct Entry {
        const void *model;
        const EqoaBone *bones;
        const EqoaSkinNode *nodes;
        unsigned count,slot;
    };
    Entry entries[48];
    unsigned used=0,requests=0,hits=0,bones=0,reused=0;
    unsigned slot=0;
    void reset(){used=requests=hits=bones=reused=slot=0;samples.reset();}
    void remove(const EqoaSkinNode *nodes){
        // A second submission can advance the pose. Invalidate before
        // overwriting the bone inputs, including when playback fails.
        for(unsigned i=0;i<used;i++)if(entries[i].nodes==nodes){
            entries[i]=entries[--used];
            break;
        }
    }
    bool update(const void *model,EqoaSkinNode *target,const EqoaBone *source,unsigned n){
        slot=0;
        if(!model||!target||!source||!n||n>EQOA_BONES)return false;
        requests++;bones+=n;
        for(unsigned i=0;i<used;i++){
            const auto &e=entries[i];
            if(e.model!=model||e.count!=n||e.nodes==target)continue;
            unsigned j=0;
            for(;j<n;j++)if(std::memcmp(&e.bones[j].local,&source[j].local,sizeof(EqoaPose)))break;
            if(j!=n)continue;
            // The animation header and bind data are immutable for an
            // ActorInfo. Retain a private copy for weapons and particles.
            std::memcpy(target,e.nodes,n*sizeof(EqoaSkinNode));
            hits++;reused+=n;slot=e.slot;
            return true;
        }
        if(eqoa_skin_update(target,source,n))return false;
        // The slot identifies this exact model-space pose until reset().
        // request numbers are never recycled if an owner is resubmitted.
        slot=requests<=48?requests:0;
        if(used<sizeof entries/sizeof entries[0])entries[used++]={model,source,target,n,slot};
        return true;
    }
};
}
