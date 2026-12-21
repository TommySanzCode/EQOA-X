// Exercise the exact-match rule against the reconstructed scalar skin path.
#include "shared_pose.hpp"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cmath>

struct Actor {
    EqoaBone bones[EQOA_BONES];
    EqoaSkinNode nodes[EQOA_BONES];
    void initialize(){
        for(unsigned i=0;i<EQOA_BONES;i++){
            EqoaSkinNode &node=nodes[i];
            node.parent=i?int((i-1)/2):-1;
            node.bind.value[3]=node.bind.value[4]=1;
            node.bind.value[5]=float(i)/10;
            node.fix[0]=node.fix[1]=node.fix[2]=1;
        }
        assert(!eqoa_skin_bind(nodes,bones,EQOA_BONES));
        for(auto &b:bones)b.local=b.bind_local;
    }
};
static Actor actors[52];
static skinning::Frame poses;
static bool test(const void *model,Actor &a){
    EqoaSkinNode reference[EQOA_BONES];
    std::memcpy(reference,a.nodes,sizeof reference);
    assert(!eqoa_skin_update(reference,a.bones,EQOA_BONES));
    unsigned hits=poses.hits;
    assert(poses.update(model,a.nodes,a.bones,EQOA_BONES));
    assert(!std::memcmp(reference,a.nodes,sizeof reference));
    return poses.hits>hits;
}
int main(){
    for(auto &a:actors)a.initialize();
    for(unsigned frame=0;frame<160;frame++){
        poses.reset();
        for(unsigned i=0;i<52;i++){
            Actor &a=actors[i];
            for(auto &b:a.bones)b.local=b.bind_local;
            a.bones[6].local.value[7]=float(frame)*.003f;
            if(i%9==3)a.bones[66].local.value[2]=1e-7f;
            bool hit=test(actors+(i%3),a);
            if(i<=3)assert(!hit&&poses.slot==i+1);
            else assert(hit&&poses.slot==(i%9==3?4:i%3+1));
        }
        poses.remove(actors[1].nodes);
        actors[1].bones[10].local.value[1]+=.2f;
        assert(!test(actors+1,actors[1])&&!poses.slot);
        assert(!test(actors+1,actors[4]));
        assert(test(actors+1,actors[7]));
        assert(poses.requests==55&&poses.hits==49);
    }
    poses.reset();
    for(auto &a:actors)assert(!test(&a,a));
    assert(poses.used==48);
    poses.reset();
    assert(!poses.update(actors,actors->nodes,actors->bones,EQOA_BONES+1));
    std::puts("8,852 skeletons matched. Distinct models, late bone edits, repeat submissions, frame resets and pool limits covered.");
}
