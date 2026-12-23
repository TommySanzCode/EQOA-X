// Extended pages stay off the field unless explicitly opened or enabled.
constexpr unsigned edition=1u<<23,update14e=1u<<25,update14f=1u<<28,update14g=1u<<29,update14h=1u<<30;
unsigned edit_code,edit_rev,form_notice;bool by_expiry,include_stats;
// Freeze the exact values shown on the review screen.
struct Review {unsigned kind,code,revision,memory,times;char text[96];} review;
struct DyeEdit {
    bool edit,alpha;
    unsigned revision,token,rgba,component;
    void change(int delta){
        const unsigned shift=(3-component)*8;
        int value=int((rgba>>shift)&255)+delta;
        if(value<0)value=0;
        if(value>255)value=255;
        rgba=(rgba&~(255u<<shift))|(unsigned(value)<<shift);
    }
} picker;
bool color_value(const char *src,unsigned &value){
    if(strlen(src)!=8)return false;
    unsigned result=0;
    for(unsigned i=0;i<8;++i){
        const char c=src[i];
        if(!((c>='0'&&c<='9')||(c>='A'&&c<='F')))return false;
        result=result*16+unsigned(c>='A'?c-'A'+10:c-'0');
    }
    value=result;return true;
}
float body_ratio(const char *text){
    if(*text!='@')return 1;
    unsigned size=0;
    for(int i=1;i<=5;++i){
        if(text[i]<'0'||text[i]>'9')return 1;
        size=size*10+unsigned(text[i]-'0');
    }
    return text[6]==' '&&size?float(size)*.001f:1.f;
}
// Preview only the selected report row. Do not change the actor received
// from the server, its equipment data, or the pose used by the swing test.
bool context(unsigned kind){
    const auto &p=s.picker;
    return (s.extras&update14g)&&p.serial==s.report.serial&&p.token==s.report.page&&p.kind==kind&&p.slots;
}
bool grooming(){return l.which==16&&(context(1)||context(3));}
bool has_preview(){
    return (s.report.rows[0].code>>8)||grooming()||context(2);
}
bool dye_preview(){
    const auto &r=s.report;
    if(l.page!=Page::reports||waiting||!(g.held&PAD_WHITE)||r.kind!=l.which||
       l.cursor>=r.count||!(s.extras&update14e))return false;
    const auto &a=r.rows[l.cursor];
    if(l.which==18)return a.code&&media_actor(a.code);
    if(l.which!=16||!(s.extras&(1u<<16))||!has_preview())return false;
    if(picker.edit)return picker.revision==r.serial&&picker.token==r.page;
    return a.code&&a.code<=252&&strlen(a.label)==15;
}
// The list replaces all previously dyed pets. Match both keys so a
// resummon using another body never inherits a stale tint.
void pet_colors(Creature &a,PetColors &copy){
    a.pet_rule=0;a.pet_paint=nullptr;
    for(unsigned i=0;i<s.clothing_count;i++){
        const auto &p=s.clothing[i];
        if(p.id==a.instance&&p.model==a.model){a.pet_paint=p.paint;a.pet_rule=1;break;}
    }
    for(unsigned i=0;!a.pet_rule&&i<s.color_count;i++){
        const auto &p=s.colors[i];
        if(p.id==a.instance&&p.model==a.model){a.pet_paint=p.paint;break;}
    }
    if(!grooming()||!dye_preview())return;
    const auto &p=s.picker.target;
    if(p.id!=a.instance||p.model!=a.model)return;
    unsigned color=picker.rgba;
    if(!picker.edit&&!color_value(s.report.rows[l.cursor].label+7,color))return;
    copy=p;
    for(unsigned i=0;i<2;i++)if(s.picker.slots&(1u<<i))copy.paint[i]=color;
    a.pet_paint=copy.paint;a.pet_rule=context(3);
}
void preview_gear(Creature &a,Appearance &copy){
    if(!dye_preview()||l.which!=16||grooming())return;
    const auto &r=s.report;
    const unsigned mask=r.rows[0].code>>8;
    uint8_t rgba[4]={};
    unsigned color=picker.rgba;
    if(!picker.edit&&!color_value(r.rows[l.cursor].label+7,color))return;
    for(unsigned i=0;i<4;++i)rgba[i]=uint8_t(color>>(24-i*8));
    if(a.details)copy=*a.details;
    copy.id=a.instance;a.details=&copy;
    if(context(2)){
        const auto &data=s.picker.target;
        for(unsigned i=0;i<4;i++)if(s.picker.slots&(1u<<i)){
            auto &effect=copy.aura[9+i];
            effect.source=data.id;effect.kind=uint8_t(data.model);effect.nodes=uint8_t(data.paint[0]);
            memcpy(effect.color,rgba,4);
        }
        return;
    }
    for(unsigned i=0;i<6;i++){
        if(mask&(1u<<i))memcpy(a.look.dyes[i],rgba,4);
        if(mask&(1u<<(11+i)))memcpy(copy.trims[i],rgba,4);
    }
    for(unsigned i=0;i<3;i++)if(mask&(1u<<(6+i)))memcpy(a.look.weapons[i],rgba,4);
    if(mask&(1u<<9))memcpy(a.look.robe_color,rgba,4);
    if(mask&(1u<<10))a.cape_color=color;
}

unsigned refresh,confirm_code,confirm_stamp,confirm_tick,profile,armed,rotation,last_try;
bool greeted;
constexpr const char *pages[]={"Xbox Community","Gear Comparison","Chat Item Links","Item Details",
    "Mail Attachments","Board of Memories","Mercenaries","Dye and Grooming","Account Options",
    "Race Options","Report a Crash","Auto-Cast","Server Features","Player Details","Mercenary Options","Review","Mercenary"};
bool offered(unsigned k){
    if(k==20)return s.retail_caps&&!(s.live_flags&(field_hud::rotation_locked|field_hud::map_locked));
    if(k==11)return s.extras&4096;
    if(k==14)return s.extras&16384;
    if(k>=15&&k<=19)return s.extras&(1u<<k);
    return true;
}
void reset(){
    restore_directory=false;duration_filter=0;picker={};review={};greeted=false;by_expiry=include_stats=false;form_notice=0;armed=0;confirm_code=0;waiting=false;focus_id=none;
}
void tick(bool valid){
    if(!offered(20))armed=0;
    if(!s.retail_caps)return;
    if(!greeted)greeted=send(15,0x58421404,0x58421405,0x58421406,"14i");
    if(!(s.extras&(1u<<26)))form_notice=0;
    else if(!form_notice&&valid&&!s.dead&&l.page==Page::play){
        form_notice=1;hint("Board registration ready. Open Community, then Board of Memories.");
    }
    if(!valid||s.dead){armed=0;return;}
    if(!armed||s.intro.serial||!g.attack||l.page!=Page::play||g.aim.manual||g.initial||g.pressed||
        g.tick-last_try<1500||active_cast()||g.body_state!=2||s.max_power<=0)return;
    auto *e=find(g.target);
    if(!e||!e->hp||e->gait==14||(e->role==2||e->role==3)||!targetable(*e)||(e->flags&128))return;
    for(unsigned j=0;j<3;j++){
        unsigned id=notes::data.spell[armed-1][rotation++%3];
        if(!id)continue;
        for(unsigned k=0;k<10;k++){
            auto a=slot(k);
            if(!a||a->id!=id||cooldown(id)||a->cost>s.power||int(s.player.who.level)<a->level)continue;
            float d2=0;
            for(int t=0;t<3;t++){float d=view.walker[t]-e->pos[t];d2+=d*d;}
            if(a->range>0&&d2>a->range*a->range)continue;
            last_try=g.tick;
            cast_skill(*a);return;
        }
    }
    last_try=g.tick;
}
void expect(unsigned kind){
    if(l.page!=Page::reports||l.which!=kind)open(kind);
    confirm_code=0;waiting=true;stamp=s.report.serial;refresh=g.tick;
}
void query(unsigned k,unsigned op,unsigned value=0,unsigned rev=0,unsigned other=0,const char *msg=""){
    if(send(op,value,rev,other,msg))expect(k);
    else hint("Could not reach the host.");
}
bool confirm(unsigned code){
    if(confirm_code==code&&confirm_stamp==s.report.serial&&g.tick-confirm_tick<4500){
        confirm_code=0;return true;
    }
    confirm_code=code;confirm_stamp=s.report.serial;confirm_tick=g.tick;
    return false;
}
void extended_edit(){
    pop();
    if(g.edit_kind==58){
        if(edit_rev==s.report.serial&&l.which==25&&s.report.kind==25&&*g.entry)query(25,47,edit_code,edit_rev,0,g.entry);
        else if(*g.entry)hint("This hire changed. Choose it again.");
        return;
    }
    if(g.edit_kind==56||g.edit_kind==57){
        if(edit_rev!=s.report.serial){hint("This page changed. Try again.");return;}
        if(g.edit_kind==56)query(14,36,edit_code,edit_rev,0,g.entry);
        else{
            review={57,edit_code,edit_rev,0,0,{}};
            snprintf(review.text,sizeof review.text,"%.40s",g.entry);
            open(24);
        }
        return;
    }
    if(!*g.entry)return;
    if(g.edit_kind==55){
        const auto &stats=performance.route();
        const bool attach=include_stats&&(s.extras&update14e)&&stats.count;
        review={55,g.tick?g.tick:1,0,attach?performance.kib:0,
                attach?((stats.p99&65535u)|(stats.worst<<16)):0,{}};
        snprintf(review.text,sizeof review.text,"%.95s",g.entry);
        include_stats=false;open(24);return;
    }
    auto &a=g.options;
    char buf[64];for(auto &ch:g.entry)if(ch>='A'&&ch<='Z')ch+=32;
    auto vol=[](float x){return unsigned(fminf(9,fmaxf(0,x*9+.5f)));};
    snprintf(buf,sizeof buf,"xb_%.13s XB15%u%u%u%u%u%u%u%u%u%u%u%u",g.entry,
        a.battle_music,a.sound_output,a.third_person,a.pitch_axis,vol(a.fx_volume),vol(a.music_volume),
        a.soft_keyboard,a.damage_disabled,a.faction_disabled,a.loot_disabled,a.auto_attack,a.vibration);
    character_options::encode(buf+strlen(buf));
    query(17,31,0,0,0,buf);
}
void apply_settings(const char *x){
    auto display=character_options::live;
    const bool extended=strlen(x)==32&&!memcmp(x,"XB15",4);
    if(extended){if(!character_options::decode(x+16,display))return;}
    else if(strlen(x)!=16||memcmp(x,"XB14",4))return;
    unsigned d[12]={};
    for(int i=0;i<12;i++){
        if(x[4+i]<'0'||x[4+i]>"911199111111"[i])return;
        d[i]=unsigned(x[4+i]-'0');
    }
    auto a=g.options;
    a.battle_music=d[0];if(!extended)a.sound_output=d[1];a.third_person=d[2];a.pitch_axis=d[3];
    a.fx_volume=d[4]/9.f;a.music_volume=d[5]/9.f;if(!extended)a.soft_keyboard=d[6];
    a.damage_disabled=d[7];a.faction_disabled=d[8];a.loot_disabled=d[9];a.auto_attack=d[10];if(!extended)a.vibration=d[11];
    if(character_options::store(a,display))hint("Character options saved.");
    else{g.options=a;character_options::live=display;hint("Options changed for this session.");}
    sound_settings(&g.options);
    pop();
}
constexpr unsigned more[]={20,11,14,15,16,17,18,19,21};
void extra_keys(){
    auto &r=s.report;
    if(l.which==24){
        if(hit(A)){
            const auto item=review;review={};pop();
            if(item.kind==55)query(19,33,item.code,item.memory,item.times,item.text);
            else if(item.kind==57&&item.revision==r.serial&&r.kind==15)
                query(15,38,item.code,item.revision,0,item.text);
            else hint("Menu changed. Reopen to refresh.");
        }
        return;
    }
    if(l.which==9){
        select(9);l.first=l.cursor/7*7;
        if(l.cursor==7&&hit(X)&&(s.extras&update14e)){
            include_stats=!include_stats;return;
        }
        if(!hit(A)||vertical())return;
        unsigned k=more[l.cursor];
        if(!offered(k)){hint(k==16?"Visit a dye service first.":"This host has not offered that service.");return;}
        switch(k){
        case 11:query(k,19);break;
        case 14:query(k,23,0xffffffffu);break;
        case 15:query(k,24);break;
        case 16:query(k,27);break;
        case 17:query(k,29);break;
        case 18:query(k,32);break;
        case 19:edit_line(55,95,"Describe the problem (Start to review)");break;
        default:open(k);break;
        }
        return;
    }
    if(l.which==20){
        if(!offered(20)){armed=0;hint("Auto-Cast is disabled here.");pop();return;}
        select(5);
        int dx=horizontal();
        if(!l.cursor&&(dx||hit(A)))profile^=1;
        if(l.cursor>=1&&l.cursor<=3&&(dx||hit(A|X))){
            unsigned &id=notes::data.spell[profile][l.cursor-1];
            unsigned ids[11]={},count=1,pos=0;
            for(unsigned i=0;i<10;i++)if(auto a=slot(i)){if(a->id==id)pos=count;ids[count++]=a->id;}
            id=hit(X)?0:ids[cycle(pos,dx?dx:1,count)];armed=0;notes::save();
        }else if(l.cursor==4&&hit(A)){
            if(!armed){
                bool ready=false;
                for(unsigned id:notes::data.spell[profile])if(id)for(unsigned i=0;i<10;i++)
                    if(auto *a=slot(i);a&&a->id==id)ready=true;
                if(!ready){hint("Choose a memorized ability first.");return;}
            }
            armed=armed?0:profile+1;rotation=0;last_try=g.tick;
        }
        return;
    }
    if(l.which==16&&picker.edit){
        if(r.kind!=16||r.serial!=picker.revision||picker.token!=r.page||!(s.extras&(1u<<16))){
            picker={};confirm_code=0;hint("Dye offer changed.");return;
        }
        if(dye_preview())return;
        const int dy=vertical(),dx=horizontal()+(hit(PAD_RT)?16:hit(PAD_LT)?-16:0);
        if(dx||dy){
            picker.component=cycle(picker.component,dy,picker.alpha?4:3);
            picker.change(dx);confirm_code=0;
        }else if(hit(A)&&confirm(256)){
            query(16,41,picker.rgba,picker.revision,picker.token);picker={};
        }
        return;
    }
    if(dye_preview())return;
    if(l.which==21){
        if((s.extras&update14e)&&(s.extras&(1u<<22))&&hit(X))send(39,(s.extras&(1u<<27))?0:1);
        return;
    }
    if(waiting){
        if(r.serial!=stamp&&r.kind==l.which){waiting=false;l.first=l.cursor=0;}
        else if(g.tick-refresh>32000){waiting=false;hint("No response. Try again.");pop();}
        return;
    }
    if(r.kind!=l.which)return;
    if(l.cursor>=r.count)l.cursor=0;
    select(r.count);l.first=l.cursor/8*8;
    if(vertical()){confirm_code=0;return;}
    if(l.which==16&&r.count&&(s.extras&update14f)&&(r.rows[0].code&2)&&hit(X)){
        const char *label=r.rows[l.cursor].label;
        unsigned rgba=0xffffffff;
        if(!color_value(strlen(label)>=8?label+strlen(label)-8:"",rgba)||!rgba)rgba=0xffffffff;
        picker={true,bool(r.rows[0].code&1),r.serial,r.page,rgba,0};
        if(!picker.alpha)picker.rgba|=255;
        confirm_code=0;return;
    }
    if(l.which==25){
        if(r.count&&hit(PAD_LT|PAD_RT)){
            const unsigned block=cycle(l.cursor/8,hit(PAD_RT)?1:-1,(r.count+7)/8);
            l.first=l.cursor=block*8;confirm_code=0;return;
        }
        if(!r.count||!hit(A))return;
        unsigned code=r.rows[l.cursor].code;
        if(!code)return;
        if(code==0x7000||code==0x7001){
            edit_code=code;edit_rev=r.serial;
            edit_line(58,24,code==0x7000?"Save spells as":"Rename the spell set");return;
        }
        if(((code>=0x4001&&code<=0x4006)||code==0x410e||code==0x410f)&&!confirm(code))return;
        query(25,47,code,r.serial);return;
    }
    if(l.which==15&&(s.extras&update14g)&&hit(X)){query(15,42,0,r.serial);return;}
    if(l.which==17&&hit(X)&&l.cursor<r.count&&r.rows[l.cursor].code==1){
        if(confirm(0x50000+l.cursor))query(17,46,1,r.serial,0,r.rows[l.cursor].label);
        return;
    }
    if(l.which==17&&hit(Y)){edit_line(54,13,"Save or replace Xbox options named");return;}
    if((l.which==14||l.which==15||l.which==18)&&r.pages&&hit(PAD_LT|PAD_RT)){
        unsigned page=cycle(r.page,hit(PAD_LT)?-1:1,r.pages?r.pages:1);
        query(l.which,l.which==14?23:l.which==18?32:24,page);return;
    }
    if(!r.count||!hit(A))return;
    auto &a=r.rows[l.cursor];unsigned v=a.code;
    if(!v)return;
    switch(l.which){
    case 11:query(12,20,v,r.serial);break;
    case 13:if(confirm(v))query(13,22,v,r.serial);break;
    case 14:
        if(r.pages||!(s.extras&update14e))break;
        if(v>=10)query(14,36,v,r.serial);
        else if(v==4){if(confirm(v))query(14,37,0,r.serial);}
        else if(v<=3){
            edit_code=v;edit_rev=r.serial;
            edit_line(56,v==2?20:40,v==1?"Server":v==2?"Character name":"Guild (optional)");
        }
        break;
    case 15:
        if(v==0x1000||v==0x1001)query(25,47,v,r.serial);
        else if(v>=256&&(s.extras&update14e)){
            edit_code=v;edit_rev=r.serial;edit_line(57,40,"Mercenary setting (Start to review)");
        }else query(23,25,v,r.serial);
        break;
    case 16:if(v<=255&&confirm(v))query(16,28,v,r.serial,r.page);break;
    case 17:if(v==1)query(17,30,0,r.serial,0,a.label);
            else if(v==2&&confirm(v))apply_settings(a.label);break;
    case 22:if((s.extras&update14g)&&v==1&&confirm(v))query(22,43,v,r.serial);break;
    case 23:if(confirm(v)){pop();query(15,26,v,r.serial);}break;
    }
}
void extra_draw(Canvas &c){
    auto &r=s.report;
    char line[160];
    auto row=[&](unsigned i,const char *msg,unsigned color=ivory){
        int y=88+int(i-l.first)*30;c.row(63,y,514,i==l.cursor);c.text(78,y+4,msg,color,566);
    };
    if(l.which==24){
        c.center(105,review.kind==55?"Send this report to the host?":"Change this mercenary setting?",gold);
        c.wrap(85,145,470,*review.text?review.text:"(clear value)",5,ivory);
        if(review.kind==55){
            if(review.memory)snprintf(line,sizeof line,"%u KiB free   p99 %u ms   worst %u ms",
                review.memory,review.times&65535,review.times>>16);
            else snprintf(line,sizeof line,"Description only");
            c.center(296,line,sand);
        }
        c.prompt(369,"A  Confirm    B  Cancel");return;
    }
    if(l.which==16&&picker.edit){
        const char *names[]={"Red","Green","Blue","Alpha"};
        for(unsigned i=0;i<(picker.alpha?4u:3u);++i){
            snprintf(line,sizeof line,"%s     %u",names[i],(picker.rgba>>(24-i*8))&255);
            c.row(74,101+38*i,256,picker.component==i);c.text(94,105+38*i,line,ivory,322);
        }
        c.box(359,103,180,120,0xff000000u|(picker.rgba>>8));
        snprintf(line,sizeof line,"%08X",picker.rgba);c.text(410,232,line,gold);
        c.center(290,"Left / Right   1      LT / RT   16",sand);
        if(r.count&&has_preview())c.center(322,"Hold White to preview",ivory);
        c.prompt(369,confirm_code?"A  Confirm color    B  Cancel":"A  Apply    B  Back");return;
    }
    if(l.which==9){
        for(unsigned i=l.first;i<9&&i<l.first+7;i++)row(i,pages[more[i]-9],offered(more[i])?ivory:dim);
        if(l.cursor==7&&(s.extras&update14e)){
            c.center(300,include_stats?"Include free memory and frame times":"Send only your description",sand);
            c.prompt(369,"X  Toggle stats    A  Write    B  Back");return;
        }
        c.center(324,l.first?"2 / 2":"1 / 2",sand);c.prompt(369,"A  Select    B  Back");return;
    }
    if(l.which==20){
        row(0,profile?"Profile 2":"Profile 1",gold);
        for(unsigned j=0;j<3;j++){
            unsigned id=notes::data.spell[profile][j];const char *name=id?"Not memorized":"Empty";
            for(unsigned t=0;t<10;t++)if(auto a=slot(t);a&&a->id==id)name=a->name;
            snprintf(line,sizeof line,"%u     %s",j+1,name);row(j+1,line);
        }
        row(4,armed?(armed==1?"Stop profile 1":"Stop profile 2"):"Enable this profile for this visit");
        c.center(271,"Only while attacking creatures. Off on entry.",sand);
        c.prompt(369,"A  Change    X  Clear    B  Back");return;
    }
    if(l.which==21){
        const char *flags[]={"Item links","Mail attachments","Memory board","Mercenaries","Dye window","Account settings","Race options","Crash reports","Jump","Damage types","Spell effects"};
        for(unsigned i=0;i<11;i++)c.text(80+245*(i/6),106+36*(i%6),flags[i],s.extras&(4096u<<i)?gold:dim,302+245*(i/6));
        c.center(337,"Gold indicates host support.",sand);
        c.prompt(369,(s.extras&update14e)&&(s.extras&(1u<<22))?
            ((s.extras&(1u<<27))?"X  Use 24 spell effects    B  Back":"X  Try 32 spell effects    B  Back"):"B  Back");return;
    }
    if(waiting||r.kind!=l.which){c.center(203,"Waiting for the host...");c.prompt(369,"B  Back");return;}
    if(!r.count)c.center(198,"No entries.",sand);
    for(unsigned i=l.first;i<r.count&&i<l.first+8;i++){
        const auto &a=r.rows[i];
        if((l.which==10||l.which==12)&&a.code&&a.code<=1203){
            snprintf(line,sizeof line,"%.22s    %.80s",word(a.code),a.label);row(i,line);
        }else if(l.which==17&&a.code==2)row(i,"Apply these settings to this Xbox",gold);
        else{
            const bool body=l.which==18&&a.label[0]=='@'&&strlen(a.label)>7;
            const bool chip=l.which==18&&a.label[0]=='#'&&strlen(a.label)>=11;
            const bool missing=body&&a.code&&!media_actor(a.code);
            if(missing)snprintf(line,sizeof line,"%.40s   (body unavailable)",a.label+7);
            row(i,missing?line:body?a.label+7:chip?a.label+11:a.label,missing?sand:a.code?gold:ivory);
            if(l.which==18&&a.label[0]=='#'&&strlen(a.label)>=9){
                char digits[9]{};memcpy(digits,a.label+1,8);unsigned value;
                if(color_value(digits,value)&&value)c.box(522,94+int(i-l.first)*30,32,16,0xff000000u|(value>>8));
            }
            if(l.which==16&&a.code>0&&a.code<254&&strlen(a.label)==15){
                unsigned rgb=0;for(int j=7;j<13;j++){char h=a.label[j];rgb=rgb*16+(h>='A'?h-'A'+10:h-'0');}
                c.box(522,94+int(i-l.first)*30,32,16,0xff000000u|rgb);
            }
        }
    }
    if(l.which==25){
        const char *choice=confirm_code==0x410e?"Destroy cheaper loot when full?":
            confirm_code==0x410f?"Collect loot from every hire?":
            confirm_code==0x4001?"Clear all ten spells?":confirm_code==0x4002?"Restore automatic spells?":
            confirm_code==0x4003?"Clear this slot?":confirm_code==0x4004?"Load this spell set?":
            confirm_code==0x4005?"Overwrite this saved set?":"Delete this saved set?";
        if(confirm_code&&g.tick-confirm_tick<4500){
            c.center(336,choice,gold);c.prompt(369,"A  Confirm       B  Cancel",gold);
        }else{
            if(r.count>8){snprintf(line,sizeof line,"%u / %u",l.first/8+1,(r.count+7)/8);c.center(336,line,sand);}
            c.prompt(369,r.count>8?"LT / RT  Page    A  Select    B  Back":"A  Select     B  Back");
        }
        return;
    }
    if(l.which==17&&confirm_code>=0x50000)c.prompt(369,"X  Delete this saved set      B  Cancel",gold);
    else if(confirm_code&&g.tick-confirm_tick<4500)c.prompt(369,"A  Confirm selection    B  Cancel",gold);
    else if(l.which==14&&!r.pages)c.prompt(369,"A  Select    B  Back");
    else if(l.which==14||l.which==15||l.which==18){
        snprintf(line,sizeof line,"%u / %u",r.page+1,r.pages);c.center(333,line,sand);
        c.prompt(369,l.which==18&&(s.extras&update14e)?"LT / RT  Page    Hold White  Body    B  Back":
            l.which!=15?"LT / RT  Page    B  Back":(s.extras&update14g)?"LT / RT  Slot    X  Page    A  Edit    B  Back":"LT / RT  Slot    A  Edit    B  Back");
    }else if(l.which==16&&r.count&&(s.extras&update14f)&&(r.rows[0].code&2))
        c.prompt(369,has_preview()?"X  Custom   White  Preview   A  Select   B  Back":"X  Custom    A  Select    B  Back");
    else if(l.which==16&&r.count&&(r.rows[0].code>>8))c.prompt(369,"Hold White  Preview    A  Select    B  Back");
    else c.prompt(369,l.which==17?"A  Load    Y  Save    X  Delete    B  Back":l.which==13?"A  Claim all    B  Back":
        l.which==10||l.which==12||l.which==18||l.which==19?"B  Back":"A  Select    B  Back");
}
