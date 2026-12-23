// One Quick Chat choice per empty ability slot. The server owns memorized
// spells. This local file can neither change a spell nor replay controller input.
namespace quick_gems {
struct Choice {char label[64],line[128];};
struct Book {
    unsigned tag,scope,who;
    Choice choice[10];
    unsigned sum;
    unsigned checksum()const{
        unsigned v=2166136261u;
        const auto *bytes=reinterpret_cast<const unsigned char*>(this);
        for(unsigned i=0;i<sizeof(Book)-sizeof sum;i++)v=(v^bytes[i])*16777619u;
        return v;
    }
};
static_assert(sizeof(Book)==1936);
Book book{};
unsigned seen;
bool allowed(){
    return s.retail_caps&&s.field_caps&&(s.live_flags&field_hud::quick_gems)
        &&!(s.live_flags&field_hud::map_locked);
}
void leaf(char (&name)[32]){
    snprintf(name,32,"G%08X%08X.DAT",notes::scope,notes::data.who);
}
void save(){
    char name[32];leaf(name);
    book.sum=book.checksum();
    if(!book.scope||!book.who||!save_set(name,&book,sizeof book))
        hint("Shortcut changes last until you leave.");
}
bool printable(const char *p,unsigned n){
    for(unsigned i=0;i<n;i++){
        if(!p[i])return true;
        if(p[i]<32||p[i]>126)return false;
    }
    return false;
}
void sync(){
    if(seen==s.skill_seq)return;
    seen=s.skill_seq;
    bool changed=false;
    for(unsigned i=0;i<10;i++)if(book.choice[i].line[0]&&slot(i)){
        book.choice[i]={};changed=true;
    }
    if(changed)save();
}
void enter(){
    char name[32];leaf(name);
    if(!notes::scope||!notes::data.who||!save_get(name,&book,sizeof book)||
       book.tag!=0x314d4547||book.scope!=notes::scope||book.who!=notes::data.who||
       book.sum!=book.checksum()){
        book={0x314d4547,notes::scope,notes::data.who,{},0};
    }
    for(auto &a:book.choice)
        if(!printable(a.label,sizeof a.label)||!printable(a.line,sizeof a.line)||!*a.label)a={};
    seen=~s.skill_seq;
    sync();
}
// Called after the bar has resolved a slot to an empty server entry.
const Choice *empty(unsigned i){
    if(!allowed()||i>=10||!book.choice[i].line[0])return nullptr;
    return &book.choice[i];
}
bool put(unsigned i,const QuickEntry &entry){
    if(!allowed()||i>=10||slot(i)||!*entry.label||!*entry.line||entry.child!=none||
       !printable(entry.label,sizeof entry.label)||!printable(entry.line,sizeof entry.line))return false;
    auto &choice=book.choice[i];
    if(!strcmp(choice.line,entry.line)){choice={};hint("Quick Chat shortcut removed.");}
    else {
        choice={};
        strcpy(choice.label,entry.label);strcpy(choice.line,entry.line);
        hint("Quick Chat shortcut set. Press Y to use it.");
    }
    save();
    return true;
}
}
