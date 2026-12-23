// Presentation-only smoothing. The server continues to own entity identity,
// movement updates, teleport destinations and interaction outcomes.
struct RemotePose {
    unsigned id,model,at,period;
    float amount(unsigned tick)const{return period?fminf(1.f,(tick-at)/float(period)):1.f;}
    float from[3],to[3],start,turn,tilt,rise;
    npc_ground::Track ground;
};
struct Interpolation {
    RemotePose samples[2][MAX_ENTITIES];
    unsigned side,count,sequence,at;
} motion;
static_assert(MAX_ENTITIES<=255,"one-based presentation indices must fit in a byte");
void smooth_actors(){
    if(!s.entity_count){motion.count=0;return;}
    if(s.entity_seq!=motion.sequence||s.entity_count!=motion.count){
        auto &next=motion.samples[1-motion.side];auto &prev=motion.samples[motion.side];
        unsigned elapsed=g.tick-motion.at;
        unsigned period=elapsed<60?60:elapsed>140?140:elapsed;
        // Packets can reorder the whole crowd. Index just the preceding
        // snapshot, chaining in source order so duplicate IDs still pick
        // the first matching model. Zero terminates each one-based chain.
        auto bucket=[](unsigned id){return (id*2654435761u)>>26;};
        unsigned char first[64]={},link[MAX_ENTITIES];
        if(elapsed<=450)for(unsigned k=motion.count;k;k--){
            unsigned h=bucket(prev[k-1].id);
            link[k-1]=first[h];first[h]=(unsigned char)k;
        }
        for(unsigned j=0;j<s.entity_count;j++){
            auto &e=s.entities[j];auto &q=next[j];
            q.id=e.id;q.model=e.model;q.at=g.tick;q.period=period;
            memcpy(q.from,e.pos,12);memcpy(q.to,e.pos,12);q.start=e.heading;q.turn=0;
            q.tilt=e.pitch;q.rise=0;q.ground={};
            if(elapsed>450||e.id==s.player.who.id)continue;
            for(unsigned k=first[bucket(q.id)];k;k=link[k-1]){
                auto &a=prev[k-1];
                if(a.id!=q.id||a.model!=q.model)continue;
                float dist=0;
                for(int i=0;i<3;i++){float d=a.to[i]-q.to[i];dist+=d*d;}
                if(dist>64.f)break;
                // Repeating a pose during another entity's update should
                // let the current step or turn finish.
                if(dist==0.f&&fabsf(e.heading-(a.start+a.turn))<.0001f&&
                   fabsf(e.pitch-(a.tilt+a.rise))<.0001f){q=a;break;}
                q.ground=a.ground;
                if(q.to[0]!=a.to[0]||q.to[2]!=a.to[2])q.ground.moved=true;
                const float u=a.amount(g.tick);
                for(int i=0;i<3;i++)q.from[i]=a.from[i]+(a.to[i]-a.from[i])*u;
                q.start=a.start+a.turn*u;
                q.tilt=a.tilt+a.rise*u;q.rise=e.pitch-q.tilt;
                float diff=e.heading-q.start;
                q.turn=diff==0.f?diff:atan2f(sinf(diff),cosf(diff));
                break;
            }
        }
        motion.side^=1;motion.count=s.entity_count;motion.sequence=s.entity_seq;
        motion.at=g.tick;
    }
    for(unsigned i=0;i<motion.count;i++){
        auto &e=s.entities[i];auto &q=motion.samples[motion.side][i];
        const float u=q.amount(g.tick);
        for(unsigned j=0;j<3;j++)e.pos[j]=q.from[j]+(q.to[j]-q.from[j])*u;
        e.heading=q.start+q.turn*u;
        e.pitch=q.tilt+q.rise*u;
    }
}

// Name joints, attachments, shadows and effects follow this transform.
// Preserve the network position for interaction and interpolation.
void ground_creature(Creature &a,const Entity &e,unsigned index,const float *eye){
    if(index>=motion.count)return;
    auto &q=motion.samples[motion.side][index];
    if(q.id!=e.id||q.model!=e.model)return;
    auto &t=q.ground;
    if(!npc_ground::allowed(e.kind,e.role,e.gait,e.walk_flags)||(e.status&1)){
        t={};return;
    }
    t.update(e.gait==1||e.gait==2||e.gait==3||e.gait==10||e.gait==11,e.gait==14,g.tick);
    if(!t.moved&&!t.dead)return; // preserve deliberately placed stationary spawns
    const float dx=a.pos[0]-eye[0],dz=a.pos[2]-eye[2];
    if(dx*dx+dz*dz>=54*54)return;
    if(!npc_ground::support(t.floor,{a.pos[0],a.pos[1],a.pos[2]}))return;
    auto info=media_actor(a.model);
    if(!info||!info->anim_size)return;
    a.pos[1]=t.floor.height;
    npc_ground::tilt(t.floor,info->skeleton,a.heading,t.death(g.tick),a.pitch,a.roll);
}

bool in_group(unsigned id){
    for(unsigned j=0;j<s.members;j++)if(s.group[j].id==id)return true;
    return false;
}
void names(Canvas &c){
    // VINameSprite is attached to the name joint. A static sign can have
    // its own invisible actor for the caption. The sign itself has no plate.
    struct Label {const char *text;float distance;int left,top,width;float head[3];};
    Label options[MAX_ENTITIES];
    unsigned char order[MAX_ENTITIES];
    unsigned n=0;
    static char full[MAX_ENTITIES][84];
    auto label=[&](unsigned row){
        const auto &e=s.entities[row];const unsigned id=e.id;
        namespace co=character_options;
        const auto policy=co::get(co::names);
        if(policy==3||(id!=g.target&&(policy==2||(policy==1&&id!=s.pet&&!in_group(id)))))return;
        const float *foot=e.pos;
        float d=0;
        for(int k=0;k<3;k++){float v=foot[k]-view.camera_origin[k];d+=v*v;}
        if(d>22*22)return;
        const char *name=e.name;
        if(e.role==2)for(unsigned i=0;i<s.label_count;++i){
            const auto &tag=s.labels[i];if(tag.id!=id)continue;
            if(*tag.surname){
                snprintf(full[row],sizeof full[row],"%.39s %.39s",e.name,tag.surname);name=full[row];
            }
            break;
        }
        if(!name[0])return;
        if(co::get(co::cues)){
            const char *tag=id==s.pet?"[Pet]":in_group(id)?"[Group]":e.role==2?"[Player]":"[NPC]";
            char temp[84];snprintf(temp,sizeof temp,"%s %.72s",tag,name);
            snprintf(full[row],sizeof full[row],"%s",temp);name=full[row];
        }
        float p[3]={foot[0],foot[1]+2.f,foot[2]},m[16],x,y;
        const int node=actor_slot(id,3,m);
        if(node==2){
            for(int k=0;k<3;k++)p[k]=m[12+k]+.6f*m[4+k];
        }else if(node==1||e.role!=2)return; // only a player still loading gets a fallback
        if(!project(p,x,y))return;
        int w=c.width(name),left=320+(int)(320*x)-w/2,top=240-(int)(224*y)-14;
        if(left<24||left+w>=616||top<38||top>405)return;
        if(id==g.target)d=-1.f; // keep the current target when labels overlap
        options[row]={name,d,left,top,w,{p[0],p[1],p[2]}};
        unsigned i=n++;
        while(i&&options[order[i-1]].distance>d){order[i]=order[i-1];--i;}
        order[i]=(unsigned char)row;
    };
    // The field reference labels other people. Self remains available on LT.
    for(unsigned j=0;j<s.entity_count;j++){
        const auto &e=s.entities[j];
        if(!e.model||e.id==s.player.who.id)continue;
        label(j);
    }
    unsigned shown=0;
    for(unsigned i=0;i<n&&shown<24;i++){
        const unsigned row=order[i];const auto &a=options[row];bool overlap=false;
        for(unsigned j=0;j<shown;j++){
            const auto &b=options[order[j]];
            if(a.left<b.left+b.width+5&&a.left+a.width+5>b.left&&a.top<b.top+18&&a.top+18>b.top){overlap=true;break;}
        }
        if(overlap)continue;
        // Only test world triangles for a label that still fits. A hidden
        // label never reserves space, even when it belongs to the target.
        const auto &e=s.entities[row];
        if(media_name_hidden(view.camera_origin,a.head,e.pos,view.near_value))continue;
        unsigned color=e.role<2?0xffd4c06f:(e.name_style&1)?0xff5aff50:0xff64afdc;
        if(in_group(e.id))color=green;
        namespace co=character_options;
        auto category=e.id==s.pet?co::pet:in_group(e.id)?co::party:
            e.id==g.target&&s.target_info&&s.target_disposition<2?co::enemy:e.role==2?co::player:co::npc;
        color=co::role(category,color);
        unsigned mark=0;
        if(s.extras&2048)for(unsigned k=0;k<s.label_count;k++)if(s.labels[k].id==e.id)mark=s.labels[k].mark;
        if(mark==1||mark==2){
            const bool words=co::get(co::signs)!=0;
            c.center(a.top-19,mark==1?(words?"! Quest":"!"):(words?"? Return":"?"),0xffffdb26,a.left+a.width/2);
        }
        if(co::get(co::contrast)){
            c.text(a.left-1,a.top,a.text,ink);c.text(a.left,a.top-1,a.text,ink);
            c.text(a.left,a.top+1,a.text,ink);c.text(a.left+1,a.top,a.text,ink);
        }
        c.text(a.left+1,a.top+1,a.text,0xff0b0807);c.text(a.left,a.top,a.text,color);
        order[shown++]=(unsigned char)row;
    }
}
