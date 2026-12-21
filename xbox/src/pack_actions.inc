// VIWndItemMenu actions. The held item is a key plus a host revision.
// The server supplies all mutations, including the order after an Arrange.
namespace pack_actions {
enum Stage : unsigned { closed,menu,move,quantity,confirm,sets,tiles };
struct Action {unsigned key,stamp,index,count,row,set;};
Action op{};
bool send(unsigned action,unsigned key,unsigned value,unsigned stamp){
    if(!stamp||s.pack_stamp!=stamp){hint("Inventory changed. Try again.");return false;}
    unsigned req[]={action,key,value,stamp};
    if(!request(PACK_ACTION,req,sizeof req)){hint("Inventory request failed.");return false;}
    return true;
}
bool weapon(unsigned index,const char *name=nullptr){
    if(!s.has_sets||index>4||(name&&index==4))return false;
    if(!name&&index<4&&s.weapons[index].main==none){hint("Empty weapon set.");return false;}
    struct {unsigned save,set;char label[32];} req{unsigned(name!=nullptr),index,{}};
    if(name)snprintf(req.label,sizeof req.label,"%.15s",name);
    return request(SET_ACTION,&req,sizeof req);
}
bool valid(){
    return op.stamp&&op.stamp==s.pack_stamp&&op.index<s.item_count&&s.items[op.index].id==op.key;
}
void edited(){
    pop();
    if(l.page==Page::bag&&valid()&&*g.entry)weapon(op.set,g.entry);
    else hint("Weapon set unchanged.");
    l.which=closed;
}
void begin(){
    if(!s.pack_stamp){hint("Waiting for inventory.");return;}
    reports::confirm_code=0;
    op={s.items[l.cursor].id,s.pack_stamp,l.cursor,1,0,0};l.which=menu;
}
// An optional view over the host's slots. Sorting never sends Arrange.
struct Grid {
    unsigned order[MAX_GEAR],sort,pos;
    void build(unsigned selected){
        pos=0;
        auto before=[&](unsigned a,unsigned b){
            const Gear &x=s.items[a],&y=s.items[b];
            if(sort==1)return strcmp(x.name,y.name)<0;
            if(sort==2)return x.count>y.count;
            if(sort==3)return (x.equip>=0)&&(y.equip<0);
            return false;
        };
        for(unsigned i=0;i<s.item_count;i++){
            unsigned j=i;
            while(j&&before(i,order[j-1])){order[j]=order[j-1];--j;}
            order[j]=i;
        }
        for(unsigned i=0;i<s.item_count;i++)if(order[i]==selected)pos=i;
    }
    void input(){
        if(!valid()||!s.item_count||pos>=s.item_count){
            hint("Inventory changed. Reopen the grid.");l.which=closed;return;
        }
        if(hit(B|PAD_R3|start)){l.which=closed;return;}
        if(hit(X)){sort=(sort+1)%4;build(l.cursor);return;}
        const int delta=horizontal()+vertical()*4+(hit(PAD_RT)?16:hit(PAD_LT)?-16:0);
        if(delta){
            int next=int(pos)+delta;
            pos=next<0?0u:unsigned(next)>=s.item_count?s.item_count-1:unsigned(next);
            l.cursor=order[pos];op.index=l.cursor;op.key=s.items[l.cursor].id;return;
        }
        if(hit(A))reports::query(10,17,op.key,op.stamp);
    }
} grid;
void keys(){
    if(l.which==tiles){grid.input();return;}
    if(hit(B|start)||!valid()){
        if(!valid())hint("Inventory changed. Selection canceled.");
        else l.cursor=op.index;
        l.which=closed;return;
    }
    const Gear &item=s.items[op.index];
    const int dx=horizontal(),dy=vertical();
    if(l.which==move){
        select(s.item_count);
        if(hit(PAD_LT|PAD_RT)){turn_page(s.item_count);return;}
        if(!dy&&hit(A)){
            if(l.cursor!=op.index)send(1,op.key,s.items[l.cursor].id,op.stamp);
            l.which=closed;
        }
    }else if(l.which==quantity){
        int n=int(op.count)+dx-dy*10;
        op.count=n<1?1:n>item.count?unsigned(item.count):unsigned(n);
        if(!dx&&!dy&&hit(A))l.which=confirm;
    }else if(l.which==confirm){
        // Holding or double-tapping A must never delete an item.
        if(hit(X)&&!(g.held&A)){send(2,op.key,op.count,op.stamp);l.which=closed;}
    }else if(l.which==sets){
        op.set=cycle(op.set,dy,4);
        if(!dy&&hit(A))edit_line(52,15,"Save equipped weapons",s.weapons[op.set].name);
    }else{
        if(hit(PAD_WHITE)&&(s.extras&reports::edition)){
            l.which=closed;reports::query(10,17,op.key,op.stamp);return;
        }
        if(hit(PAD_BLACK)&&(s.extras&4096)){
            if(reports::confirm(op.key+1)){
                reports::send(18,op.key,op.stamp,g.target);l.which=closed;
            }
            return;
        }
        if(hit(Y)&&item.equip>=0&&item.equip<32&&(s.extras&128)){
            constexpr unsigned visible=0x7ff123u;
            if(!(visible&(1u<<unsigned(item.equip)))){hint("This slot has no visible appearance.");return;}
            reports::send(11,unsigned(item.equip),item.id);l.which=closed;return;
        }
        op.row=cycle(op.row,dy,s.has_sets?4:3);
        if(dy||!hit(A))return;
        if(!op.row)l.which=move;
        if(op.row==1){send(3,op.key,g.bars.selected[2],op.stamp);l.which=closed;}
        if(op.row==2){
            if(item.equip>=0){command(UNEQUIP_ITEM,item.equip,0);l.which=closed;}
            else if(item.count>0)l.which=item.count>1?quantity:confirm;
        }
        if(op.row==3)l.which=sets;
    }
}
void draw(Canvas &c){
    if(!l.which||!valid())return;
    const Gear &item=s.items[op.index];char label[80];
    if(l.which==move){
        c.window(67,362,506,70);c.text(94,375,item.name,ivory,548);
        c.prompt(400,"A  Move here    B  Cancel");return;
    }
    c.window(133,123,374,206);
    c.title(151,111,338,l.which==sets?"Weapon Sets":l.which==menu?"Inventory":"Destroy Item");
    c.text(158,143,item.name,gold,485);
    if(l.which==menu||l.which==sets){
        const bool gear=l.which==sets;
        if(!gear&&(s.extras&reports::edition))
            c.prompt(343,(s.extras&4096)?(reports::confirm_code?"Black  Confirm link to chat":"White  Compare    Black  Link in chat"):"White  Compare");
        snprintf(label,sizeof label,"Prepare on slot %u",1+g.bars.selected[2]);
        const char *actions[]={"Arrange",label,item.equip>=0?"Unequip":"Destroy","Save equipped weapons"};
        for(unsigned i=0;i<(gear||s.has_sets?4u:3u);++i){
            const int y=169+int(i)*30;
            c.row(154,y,332,i==(gear?op.set:op.row));
            const char *name=gear?s.weapons[i].name:actions[i];
            c.text(172,y+5,*name?name:"Empty",ivory,465);
        }
        if(!gear&&item.equip>=0&&item.equip<32&&(s.extras&128))
            c.prompt(296,s.hidden_slots&(1u<<item.equip)?"Y  Show    A  Select    B  Cancel":"Y  Hide    A  Select    B  Cancel");
        else c.prompt(296,"A  Select    B  Cancel");
    }else{
        snprintf(label,sizeof label,"%u of %d",op.count,item.count);
        c.center(187,label,gold);
        c.center(224,l.which==quantity?"Left / Right  1     Up / Down  10":"Permanently destroy this item?");
        c.prompt(278,l.which==quantity?"A  Next    B  Cancel":"X  Destroy    B  Cancel");
    }
}
}
