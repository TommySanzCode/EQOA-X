// Xbox-only preferences. The key is a file namespace, never a trust decision.
// IDs in the world and at the roster need not be the same.
namespace notes {
struct Order { unsigned tag,key,count,id[MAX_CHARS]; };
struct Profile { unsigned tag,key,who,spell[2][3];char quest[3][128]; };
Profile data{};
unsigned scope,roster_id;
void mix(unsigned &v,const void *p,unsigned n){
    auto b=static_cast<const unsigned char *>(p);
    while(n--)v=(v^*b++)*16777619u;
}
void name(char *out,unsigned who){
    snprintf(out,32,"P%08X%08X.DAT",scope,who);
}
void select_world(const HomeWorld &w){
    scope=2166136261u;
    mix(scope,&w,sizeof w);mix(scope,hosts.account,strlen(hosts.account));
    if(!scope)scope=1;
}
void restore_order(){
    char file[32];name(file,0);
    Order a{};
    if(!scope||!save_get(file,&a,sizeof a)||a.tag!=0x3144524f||a.key!=scope||a.count>MAX_CHARS)return;
    unsigned at=0;
    for(unsigned i=0;i<a.count;i++){
        for(unsigned j=at;j<s.character_count;j++)if(s.characters[j].id==a.id[i]){
            auto held=s.characters[j];
            while(j>at){s.characters[j]=s.characters[j-1];--j;}
            s.characters[at++]=held;break;
        }
    }
}
void order(){
    char file[32];name(file,0);
    Order a{0x3144524f,scope,s.character_count,{}};
    for(unsigned i=0;i<a.count;i++)a.id[i]=s.characters[i].id;
    if(!scope||!save_set(file,&a,sizeof a))hint("Character order lasts until you leave.");
}
void enter(){
    unsigned id=roster_id;
    if(!id){id=2166136261u;mix(id,s.player.who.name,strlen(s.player.who.name));}
    char file[32];name(file,id);
    Profile a{};
    if(scope&&id&&save_get(file,&a,sizeof a)&&a.tag==0x31445250&&a.key==scope&&a.who==id){
        for(auto &q:a.quest)q[127]=0;
        data=a;
    }else data=Profile{0x31445250,scope,id,{},{}};
}
void save(){
    char file[32];name(file,data.who);
    if(!scope||!data.who||!save_set(file,&data,sizeof data))hint("Preference lasts until you leave.");
}
bool watched(const char *key){
    for(auto &q:data.quest)if(*q&&!strcmp(q,key))return true;
    return false;
}
void toggle(const char *key){
    if(!*key)return;
    for(auto &q:data.quest)if(!strcmp(q,key)){q[0]=0;hint("Quest tracking off.");save();return;}
    for(auto &q:data.quest)if(!*q){snprintf(q,sizeof q,"%.127s",key);hint("Quest tracking on.");save();return;}
    // A completed or abandoned quest can leave the journal before the
    // player can untrack it. Only reuse a slot on an explicit new choice,
    // and only while the host actually lists the requested objective.
    auto present=[](const char *name){
        for(unsigned i=0;i<s.guide.steps;i++)if(!strcmp(name,s.guide.journal[i].name))return true;
        return false;
    };
    if(present(key))for(auto &q:data.quest)if(!present(q)){
        snprintf(q,sizeof q,"%.127s",key);hint("Quest tracking on.");save();return;
    }
    hint("Untrack one of your three quests first.");
}
}
