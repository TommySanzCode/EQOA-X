// Reconstructed VIWndGame, VIWndHUDMenu and VIWndInfluence presentation.
// The network state and ability selection still belong to the Xbox client.
namespace field_display {
constexpr int top=16;
constexpr unsigned black=0xff000000,white=0xffffffff;
unsigned opacity(float n){return unsigned(n*255+.5f);}
struct Scroll {
    unsigned which;
    int offset,dir,pause;
    int update(unsigned key,int width,int span,bool active){
        if(key!=which||width<=span)*this={key,0,1,30};
        if(width<=span)return (span-width)/2;
        if(offset+width<=span){
            if(--pause>0)dir=0;
            else {dir=1;pause=30;}
        }else if(offset>=0){
            if(!active){dir=0;pause=30;}
            else if(--pause>0)dir=0;
            else {dir=-1;pause=30;}
        }
        offset+=2*dir;
        if(offset>0)offset=0;
        if(offset<span-width)offset=span-width;
        return offset;
    }
};
Scroll target_scroll{},ability_scroll{};

// VIRaster advances the cached glyph width by one. Clip each glyph when
// scrolling. The original VIUITextScroll pauses at each edge for 30 draws.
int length(const char *p){
    int w=0;for(;*p;p++)w+=glyphs[(unsigned char)*p].w+1;
    return w;
}
void text(Canvas &c,int x,int y,const char *p,unsigned colour,float alpha,int left=0,int right=640){
    const unsigned fade=opacity(alpha);
    for(;*p&&x<right;p++){
        auto &h=glyphs[(unsigned char)*p];
        int from=x<left?left-x:0,end=x+h.w>right?right-x:h.w;
        for(int j=0;j<h.h&&from<end;j++){
            const auto *pixels=font_pixels+(h.y+j)*font_stride+h.x;
            for(int i=from;i<end;i++)if(pixels[i])
                c.blend(x+i,y+j+top,colour,(pixels[i]*fade+127)/255);
        }
        x+=h.w+1;
    }
}
// The texture covers 43 texels across a 44 pixel rotating quad. Sample
// at the centres of the destination pixels and interpolate all four channels.
static unsigned mix_pixel(unsigned a,unsigned b,unsigned t){
    const unsigned s=256-t,rb=0xff00ff;
    unsigned lo=((a&rb)*s+(b&rb)*t)>>8;
    unsigned hi=(((a>>8)&rb)*s+((b>>8)&rb)*t);
    return (lo&rb)|(hi&0xff00ff00);
}
void outlined(Canvas &c,int end,int y,const char *msg,unsigned color,float alpha){
    const int x=end-length(msg);
    text(c,x-1,y,msg,black,alpha);text(c,x+1,y,msg,black,alpha);
    text(c,x,y-1,msg,black,alpha);text(c,x,y+1,msg,black,alpha);
    text(c,x,y,msg,color,alpha);
}
void health(Canvas &c,int x,int y,int hp,float alpha){
    if(hp<0||hp>255)return;
    char msg[9];snprintf(msg,sizeof msg,"%d%%",(hp*100+127)/255);
    outlined(c,x,y,msg,character_options::meter(true,white),alpha);
}
void amount(Canvas &c,unsigned slot,int row,float alpha){
    if(!character_options::get(character_options::counts)||!s.pack_quote||s.count_quote!=s.pack_quote)return;
    unsigned n=s.belt_count[slot];if(n==none)return;
    char text[16];
    if(n<10000)snprintf(text,sizeof text,"%u",n);
    else if(n<1000000)snprintf(text,sizeof text,"%uk",n/1000);
    else snprintf(text,sizeof text,"%um",n/1000000);
    outlined(c,622,38+row*32,text,n?white:red,alpha);
}
struct Draw {
    Canvas &c;
    const char *name;
    const Skill *quick[9];
    int width(int id)const{return parts[id].w;}
    void part(int id,int x,int y,int w=-1,float alpha=1,int flags=0,int h=-1){
        const auto &p=parts[id];
        if(w==-1)w=p.w;
        if(h==-1)h=p.h;
        if(w<=0||h<=0)return;
        c.blit(p.id,x,y+top,p.x,p.y,p.w,p.h,w,h,flags,opacity(alpha),true);
    }
    void compass(const field_hud::Rose &r){
        auto atlas=sheet(parts[6].id);
        if(!atlas||atlas->w!=512||atlas->h!=512)return;
        const float k=43.f/44.f;
        for(int y=-31;y<=30;++y)for(int x=-31;x<=30;++x){
            float u=(x+.5f)*r.cs+(y+.5f)*r.sn,v=(y+.5f)*r.cs-(x+.5f)*r.sn;
            if(u< -22||u>=22||v< -22||v>=22)continue;
            // Integer and fractional texture coordinates, with a half texel
            // shift for the centres of the source samples.
            int a=int((r.u+21.f+u*k)*256.f),b=int((r.v+21.f+v*k)*256.f);
            const auto *p=atlas->data+(a>>8)+512*(b>>8);
            unsigned pixel=mix_pixel(mix_pixel(p[0],p[1],a&255),mix_pixel(p[512],p[513],a&255),b&255);
            c.blend(x+39,y+54+top,pixel,pixel>>24);
        }
    }
    void patch(unsigned i,float x,float y){
        auto p=sheet(member_patch);
        if(!p||p->w!=16||p->h!=16)return;
        unsigned mask=i==1?0x00ff00:i==2?0x0000ff:i==3?0x00ffff:0xffff00;
        for(int j=0;j<10;j++)for(int k=0;k<10;k++){
            unsigned pixel=p->data[16*(j+3)+3+k];
            c.blend(int(x+.5f)-5+k,int(y+.5f)+top-5+j,pixel&mask,pixel>>24);
        }
    }
    void tag(int id,int x,int y,float alpha){
        text(c,x+2,y+2,word(id),black,alpha);
        text(c,x,y,word(id),white,alpha);
    }
    void target_name(int x,int y,float alpha){
        int left=x-80;
        // Empty target and a new client session both reset text movement.
        int offset=target_scroll.update(*name?g.target:none,length(name),160,true);
        text(c,left+offset,y-12,name,black,alpha,left,left+160);
    }
    void ability_name(int i,int x,int y,float alpha){
        auto a=quick[i];
        const auto *gem=!a&&i<5?quick_gems::empty(g.bars.bar*5+i):nullptr;
        const char *label=a?a->name:gem?gem->label:"";
        int left=x-79;
        int offset=ability_scroll.update(a?a->id:gem?0x0b7f0000u+g.bars.bar*5+i:none,length(label),158,alpha>.35f);
        text(c,left+offset+2,y-10,label,black,alpha,left,left+158);
        text(c,left+offset,y-12,label,white,alpha,left,left+158);
    }
    void ability(unsigned i,int x,int y,float alpha){
        const auto *a=quick[i];
        if(!a&&i<5&&quick_gems::empty(g.bars.bar*5+i)){
            int left=x+11-length("Q")/2;
            text(c,left+1,y+1,"Q",black,alpha);
            text(c,left,y,"Q",white,alpha);
            return;
        }
        if(!a||!a->icon)return;
        const auto *p=sheet(a->icon);
        if(p&&p->w>=22&&p->h>=22)
            c.blit(a->icon,x,y+top,0,0,22,22,22,22,0,opacity(alpha));
        unsigned total=0,left=cooldown(a->id,&total);
        if(left&&total){
            int cover=int((26ull*left+total-1)/total);
            part(61,x-2,y+24-cover,26,alpha*.58f,0,cover);
        }
    }
    void member(int y,const char *label,int hp,bool selected,float glow){
        field_hud::plate(*this,25,20,y,174,glow);
        const int w=length(label);
        text(c,w<=160?107-w/2:27,y-2,label,black,glow,27,187);
        if(hp>=0)field_hud::gauge(*this,7,30,y+25,selected,field_hud::fraction(hp,255));
        if(character_options::get(character_options::meters)>=2)health(c,184,y+15,hp,glow);
    }
    void group(float yaw){
        auto &h=g.hud;h.group_on=false;
        int y=93;
        // The bottom strip begins at 331. Do not place party or pet plates over chat.
        const auto *pet=s.pet&&s.pet!=none?find(s.pet):nullptr;
        unsigned active=pet?1:0;
        for(unsigned i=0;i<s.members;i++)if(s.group[i].id!=s.player.who.id)++active;
        const int step=active<=5?48:188/int(active-1);
        for(unsigned i=0;i<s.members;i++){
            const auto &m=s.group[i];if(m.id==s.player.who.id)continue;
            const auto *e=find(m.id);
            int hp=e?int(e->hp):-1;
            float backup[3];const float *where=e?e->pos:nullptr;
            for(unsigned k=0;k<s.parties;k++){
                const auto &p=s.party[k];if(p.id!=m.id||!p.known)continue;
                if(!e)hp=int(p.hp);
                if(!e&&p.zone==s.player.world){
                    for(unsigned j=0;j<3;j++)backup[j]=float(p.position[j]);
                    where=backup;
                }
                break;
            }
            bool selected=g.target==m.id;h.group_on|=selected;
            member(y,m.name,hp,selected,selected?h.group:.3f);
            y+=step;
            float a,b;
            if(where&&(!selected||(g.tick-h.stamp)%1500<=1350)&&
               field_hud::marker(yaw,view.camera_origin,where,a,b))patch(i,a,b);
        }
        h.pet_on=pet&&g.target==s.pet;
        if(pet)member(y,pet->name,pet->hp,h.pet_on,h.pet);
        else h.pet=.3f;
    }
    void effects(){
        if(!s.effect_count)return;
        int x=143;
        part(159,x,15);x+=width(159);
        // VIWndInfluence draws every server slot and trims only its final cell.
        for(unsigned i=0;i<s.effect_count;i++){
            int w=width(157)-(i+1==s.effect_count?3:0);
            part(157,x,15,w,1,0,34);
            auto icon=s.effects[i].icon;
            if(icon)if(const auto *p=sheet(icon))c.blit(icon,x+3,top+21,0,0,p->w,p->h);
            x+=w;
        }
        part(160,x,15);
    }
};
void draw(Canvas &c,bool target_only=false){
    auto &h=g.hud;
    const auto &who=s.player.who;
    const auto *self=find(who.id);
    const auto *aim=g.target!=none?find(g.target):nullptr;
    unsigned hp=self?self->hp:unsigned(field_hud::fraction(s.hp,s.max_hp)*255.f);
    const bool targeting=g.target==who.id;
    const char *name=aim?aim->name:targeting?who.name:"";
    int target_hp=aim?int(aim->hp):targeting?int(hp):0;
    if(g.target!=none&&!aim&&!targeting){
        for(unsigned i=0;i<s.members;i++)if(s.group[i].id==g.target)name=s.group[i].name;
        for(unsigned i=0;i<s.parties;i++)if(s.party[i].id==g.target&&s.party[i].known)target_hp=s.party[i].hp;
    }
    h.target_on=*name!=0;
    h.step(g.tick);
    Draw d{c,name,{}};
    const float yaw=atan2f(view.camera_direction[0],view.camera_direction[2]);
    if(!target_only){
        field_hud::player(d,hp,s.power,s.max_power,who.level,s.player.xp,yaw);
        if(character_options::get(character_options::meters)==3)health(c,225,25,hp,1.f);
        d.group(yaw);
        if(s.duel.running&&s.terms.stamp&&s.terms.world==s.player.world){
            float x,y;
            if(field_hud::marker(yaw,view.camera_origin,s.terms.centre,x,y))d.patch(0,x,y);
        }
    }
    field_hud::target(d,h.target_on,target_hp,s.target_info?int(s.target_disposition):-1,h.target);
    if(character_options::get(character_options::meters)&&h.target_on&&(aim||targeting||target_hp>0))
        health(c,181,390,target_hp,h.target);
    // VIWndGame::OnDrawSelf appends this icon 25 pixels after the face.
    if(targeting&&s.player_flag>0)d.part(211,95+(h.target_on&&s.target_info?25:0),400,-1,h.target);
    if(target_only)return;
    d.effects();
    if(g.bars.bar==3&&s.has_sets){
        const unsigned row=g.bars.index();
        const char *name=row==4?word(159):s.weapons[row].name;
        field_hud::plate(d,27,430,25,162,h.list);
        static Scroll sets{};
        const int x=432+sets.update(row,length(name),158,h.list>.35f);
        text(c,x+2,25,name,black,h.list,432,590);text(c,x,23,name,white,h.list,432,590);
        d.part(158,593,20,-1,h.list);
        for(unsigned i=0;i<5;i++){
            unsigned k=(row+i)%5;
            d.part(121,593,25+i*32,34,h.list,0,i==4?28:32);
            unsigned ids[]={k==4?s.bare_icon:s.weapons[k].icon,k==4?0u:s.weapons[k].badge};
            for(auto id:ids)if(id)if(const auto *p=sheet(id);p&&p->w>=22&&p->h>=22)
                c.blit(id,599,top+28+i*32,0,0,22,22,22,22,0,opacity(h.list));
            if(k<4)amount(c,k+4,i,h.list);
        }
        d.part(158,593,181,34,h.list,2,3);
    }else if(g.bars.bar==2){
        // VIWndHUDMenu::DrawQuickList draws the four fixed slot symbols.
        constexpr unsigned icons[]={5,5,3,2};
        field_hud::plate(d,27,430,25,162,h.list);
        const auto *item=g.bars.get(s.items,s.item_count);
        const char *name=item?item->name:"";
        // Keep belt text independent of ability IDs that happen to match.
        static Scroll item_scroll{};
        const int x=432+item_scroll.update(item?item->id:none,length(name),158,h.list>.35f);
        text(c,x+2,25,name,black,h.list,432,590);
        text(c,x,23,name,white,h.list,432,590);
        d.part(158,593,20,-1,h.list);
        for(int i=0;i<4;++i)d.part(121,593,25+i*32,34,h.list,0,i==3?28:32);
        d.part(158,593,149,34,h.list,2,3);
        for(unsigned i=0;i<4;++i){
            unsigned key=(g.bars.index()+i)%4;
            d.part(icons[key],599,28+i*32,-1,h.list);
            amount(c,key,i,h.list);
        }
    }else{
        unsigned count=quick_bars::pack(s.spells,s.spell_count,d.quick,g.bars.bar);
        field_hud::ability_list(d,g.bars.index()<count?g.bars.index():0,count,h.list);
        // VIWndGame::Refresh, two ability pages. The item belt has no number.
        const char *page=g.bars.bar?"(2)":"(1)";
        const int w=length(page),x=600-w-(w>>1);
        text(c,x+2,45,page,black,h.list);
        text(c,x,43,page,white,h.list);
    }
}
}
