#pragma once
// Game thread only. The camera hears the same two dozen neighbours as a
// retail session, even if an extended session supplies more bodies.
namespace audible {
struct Characters {
    static constexpr unsigned limit=24;
    unsigned selected[limit],local;
    bool limited;
    template<class T> void choose(const T *all,unsigned n,unsigned self,const float *eye){
        limited=false;
        if(n<=limit)return;
        local=self;
        float distance[limit];
        unsigned count=0;
        for(unsigned i=0;i<n;i++){
            const auto &e=all[i];
            if(e.id==self||e.id==~0u)continue;
            const float dx=e.pos[0]-eye[0],dy=e.pos[1]-eye[1],dz=e.pos[2]-eye[2];
            float d=dx*dx+dy*dy+dz*dz;
            if(!(d>=0))d=3.4e38f;
            unsigned j=count;
            if(j==limit){
                limited=true;
                if(d>=distance[j-1])continue;
                --j;
            }else ++count;
            // Stable insertion leaves the earlier network slot ahead on ties.
            while(j&&d<distance[j-1]){
                distance[j]=distance[j-1];selected[j]=selected[j-1];--j;
            }
            distance[j]=d;selected[j]=e.id;
        }
    }
    bool hears(unsigned id)const{
        if(!limited||id==local||id==~0u)return true;
        for(auto k:selected)if(k==id)return true;
        return false;
    }
};
inline Characters characters{};

// QueryEmitters keeps 32 sound actors by radius / distance. The local mixer
// still owns its physical voices. Store squared inverse priority to avoid
// dividing by zero at the camera. A later equal key displaces the older key.
template<class Record> struct Requests {
    struct Sound {
        unsigned owner;
        const Record *record;
        float distance,level,pan;
        bool first;
    };
    static constexpr unsigned capacity=32;
    Sound item[capacity];
    unsigned count;
    void add(const Sound &s){
        if(!(s.distance<=1.f&&s.distance>=0&&s.level>0))return;
        unsigned j=count;
        if(j==capacity){
            if(s.distance>item[j-1].distance)return;
            --j;
        }else ++count;
        while(j&&s.distance<=item[j-1].distance){item[j]=item[j-1];--j;}
        item[j]=s;
    }
    void remove(unsigned owner){
        for(unsigned i=0;i<count;i++)if(item[i].owner==owner){
            for(--count;i<count;i++)item[i]=item[i+1];
            return;
        }
    }
};
}
