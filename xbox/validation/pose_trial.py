"""Controlled animation cost trials on top of the reviewed rendering fixtures."""
from pathlib import Path
import shutil
from boot.stage import substitute as sub

def defer(work,trial):
    # Defer only the final model-space matrices for hidden, unequipped
    # creatures with no visual attachments. The player, sound and animation
    # event logic continue to advance in their normal order.
    f=work/'actors.cpp'
    a=f.read_text()
    a=sub(a,'    bool animated;', '    bool animated,pose_pending;')
    a=sub(a,'    bool update(const Creature &c,unsigned now){',
          '''    bool update(const Creature &c,unsigned now,bool defer=false){
        pose_pending=false;''')
    a=sub(a,'        if(!shared_poses.update(model,skeleton,player.bones,head->bones))return false;',
          '''        // Always advance play slots, cutoffs, events and audio above.
        // Local transforms stay valid until this player is updated again.
        pose_slot=0;
        pose_pending=true;
        return defer||resolve_pose();
    }
    bool resolve_pose(){
        if(!pose_pending)return true;
        if(!shared_poses.update(model,skeleton,player.bones,head->bones))return false;
        pose_pending=false;''')
    a=sub(a,'extern "C" void actors_submit(const Creature *who){',
          '''// Equipment may emit particles or leave a weapon trail even when its
// owner is off screen. Keep those consumers on the immediate path.
static bool can_defer_pose(const Creature &c){
    if(c.local||c.details)return false;
    for(unsigned id:c.equipped)if(id)return false;
    unsigned i=attire::first(c.model);
    return i==attire::total||worn::bindings[i].model!=c.model;
}
extern "C" void actors_submit(const Creature *who){''')
    a=sub(a,'    if(p&&(!p->animated||!p->update(c,clock_ms)))p=nullptr;\n','')
    line='    const bool visible=on_screen(c,*m,base.scale);'
    a=sub(a,line,line+'''
    if(p&&(!p->animated||!p->update(c,clock_ms,!visible&&can_defer_pose(c))))p=nullptr;''')
    a=sub(a,'    if(!p)return;\n    sweep::sample(*p,c);','    if(!p||p->pose_pending)return;\n    sweep::sample(*p,c);')
    a=sub(a,'    auto &m=p->skeleton[node].model.m;',
          '''    // A hidden speaker, name label or spell can still request a joint.
    if(!p->resolve_pose())return 0;
    auto &m=p->skeleton[node].model.m;''')
    if trial:
        a='extern "C" unsigned pose_experiment;\n'+sub(a,'!visible&&can_defer_pose(c)','(pose_experiment&1)&&!visible&&can_defer_pose(c)')
    f.write_text(a)

ROWS="""    // Four independent columns. Keep the original accumulation order.
    typedef float Row __attribute__((vector_size(16)));
    Row r[4];
    __builtin_memcpy(r,b->m,sizeof r);
    for(int i=0;i<4;i++){
        Row w;
        __builtin_memcpy(&w,a->m[i],16);
        Row q=w[0]*r[0];
        q+=w[1]*r[1];
        q+=w[2]*r[2];
        q+=w[3]*r[3];
        __builtin_memcpy(out.m[i],&q,16);
    }"""

def matrix(f):
    a=f.read_text()
    start=a.index('    for (int i=0; i<4; ++i) {',a.index('static EqoaMatrix multiply('))
    original=a[start:a.index('    return out;',start)]
    a=sub(a,original,'    if(pose_experiment&2){\n'+ROWS+'\n    }else{\n'+original+'    }\n')
    f.write_text('extern unsigned pose_experiment;\n'+a)

def prepare(work,folder):
    defer(work,True)
    matrix(work/'eqoa_skin.c')
    shutil.copyfile(work/'eqoa_skin.c',folder/'eqoa_skin.c')
    f=work/'video.c'
    a=sub(f.read_text(),'acquire_target();world_start();','acquire_target();world_start();pose_experiment=arm;')
    f.write_text('unsigned pose_experiment;\n'+a)
