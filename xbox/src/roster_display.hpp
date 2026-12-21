#pragma once
// CLIENT 0x0046b608. Coordinates are in the 640 x 448 active picture.
// The same frame surrounds the preview during creation.
namespace roster_ui {
using lobby_ui::piece;
using lobby_ui::top;
using lobby_ui::white;
using lobby_ui::black;

// VIRaster::DrawCenteredString counts a pixel after each ARIALUI glyph.
// The shared Xbox glyph table contains each bitmap width without that gap.
int measure(Canvas &c,const char *caption){
    return c.width(caption)+(int)strlen(caption);
}
void text(Canvas &c,int x,int y,const char *caption,unsigned color,int right=640,bool shadow=true){
    for(int pass=shadow?2:0;pass>=0;pass-=2){
        int pen=x+pass;
        for(const char *p=caption;*p;p++){
            char ch[]={*p,0};
            const int size=glyphs[(unsigned char)*p].advance;
            if(pen+size>right+pass)break;
            c.text(pen,y+top+pass,ch,pass?black:color,right+pass);
            pen+=size+1;
        }
    }
}
void center(Canvas &c,int x,int y,const char *caption,unsigned color){
    text(c,x-measure(c,caption)/2,y,caption,color);
}
void frame(Canvas &c,const char *title){
    c.box(0,0,640,480,black);
    // The source rectangle extends one pixel past each edge. Preserve
    // its tile origin without painting the Xbox's letterbox bars.
    piece(c,32,-1,-1,642,450);
    c.box(0,top-1,640,1,black);c.box(0,top+448,640,1,black);
    const int w=measure(c,title)+64,x=(640-w)/2;
    piece(c,33,x,8);piece(c,34,x+16,8,w-32);piece(c,33,x+w-16,8,0,0,1);
    center(c,320,9,title,white);
    piece(c,51,-1,48,348,355);
    piece(c,37,-1,37,348);piece(c,40,-1,396,348);
    for(int i=1;i<=3;i++){
        piece(c,38,-1+80*i,37);piece(c,41,-1+80*i,396);
    }
    piece(c,37,358,37,262);piece(c,40,358,396,262);
    // BlitStuddedFrame steps from the outer corner by (extent / (n+1)
    // - studSize / 2), using integer arithmetic for every stud.
    for(int i=1;i<=2;i++){
        piece(c,38,347+87*i,37);piece(c,41,347+87*i,396);
    }
    for(unsigned flip=0;flip<=1;flip++){
        const int edge=flip?620:347;
        piece(c,36,edge,37,0,0,flip);piece(c,42,edge,48,11,348,flip);
        piece(c,39,edge,396,0,0,flip);
        for(int i=1;i<=3;i++)piece(c,43,edge,37+87*i,0,0,flip);
    }
    // Empty slots draw the larger dark tile over the inside edge of
    // the rails. Keep a backing for failed or unavailable live previews.
    if(l.page==Page::people&&l.cursor>=s.character_count)piece(c,91,357,47,264,349);
    else piece(c,91,358,48,262,348);
}
void row(Canvas &c,int y,const char *caption,bool active,unsigned normal=white){
    const unsigned id=active?56:53;
    piece(c,id,15,y);piece(c,id+1,26,y,298);piece(c,id+2,324,y);
    text(c,26,y,caption,active?0xffffff00:normal,324);
}
void draw(Canvas &c){
    frame(c,word(0x107));
    const unsigned first=l.cursor/8*8;
    for(unsigned k=0;k<8;k++){
        const unsigned i=first+k;
        const bool taken=i<s.character_count&&i<MAX_CHARS;
        row(c,60+30*k,taken?s.characters[i].name:word(0xdb),i==l.cursor,
            taken?white:0xffcccccc);
    }
    const bool can_delete=s.roster_stamp&&l.cursor<s.character_count;
    row(c,300,word(0xdc),l.which==roster_actions::erase||l.which==roster_actions::confirm,can_delete?white:black);
    if(can_delete)c.pad_button(47,305+top,'X');
    // CLIENT uses a 320 x 35 parchment with the top and bottom overlapping.
    piece(c,44,15,358);piece(c,45,35,358,280);piece(c,46,315,358);
    piece(c,48,15,374);piece(c,49,35,374,280);piece(c,50,315,374);
    const int exitX=45+measure(c,word(0xd4))+47;
    c.pad_button(45,368+top,'A');text(c,70,363,word(0xd4),black,335,false);
    c.pad_button(exitX,368+top,'B');text(c,exitX+25,363,word(0xa1),black,335,false);
    // Expanded rosters get an extra page for creation until the host cap.
    const unsigned pages=s.character_count<MAX_CHARS?(s.character_count+8)/8:MAX_CHARS/8;
    if(pages>1){
        char page[24];
        snprintf(page,sizeof page,"%u / %u",1+first/8,pages);
        c.draw_pad(224,368+top,PAD_ICON_DPAD_LEFT);
        text(c,248,363,page,black,299,false);
        c.draw_pad(301,368+top,PAD_ICON_DPAD_RIGHT);
    }
}
// The original client paints these two lines after VIScene::Render.
void details(Canvas &c){
    if(l.cursor>=s.character_count||l.cursor>=MAX_CHARS)return;
    const auto &a=s.characters[l.cursor];
    if(!a.level)return;
    char level[40];
    snprintf(level,sizeof level,"%s %u",word(0x1f7),a.level);
    center(c,501,340,level,white);
    if(a.profession<15)center(c,501,357,word(jobs[a.profession].name),white);
}
// UI.CSF HSprite 0x4be48b25 (Loading_Gears), meshes 0x7a3194d9 and
// 0xa65af376. Reconstruct the concentric surfaces and tapered teeth in
// 1/512 units. This is a small software approximation of the lit 3D
// draw, preserving the disc materials, node translations and turn rates.
// Reproject at each depth so the side walls show through at the rim.
void gear(Canvas &c,bool large,float angle){
    const float cs=cosf(angle),sn=sinf(angle);
    const int tx=large?-51:51,ty=large?0:87;
    const int teeth=large?10:8;
    const float radius=large?61.5f:51.f,tip=large?81.5f:68.f;
    float nx[10],ny[10];
    for(int i=0;i<teeth;i++){
        const float a=(i+.75f)*6.2831853f/teeth;
        nx[i]=cosf(a);ny[i]=sinf(a);
    }
    // Draw one material at a time. A later sheet() can evict the previous
    // tile on a cache rollover, so never retain a texture between passes.
    const unsigned id[]={0xdbecf591u,0xdbecf591u,0xdbecf591u,0x91a32aa3u,0x269d9f88u};
    const int depth[]={-10,0,10,10,26},light[]={115,154,256,215,256};
    for(int layer=0;layer<5;layer++){
        const auto *mat=sheet(id[layer]);
        if(!mat||mat->w!=64||mat->h!=64)continue;
        // CLIENT 0x0040a758, viewport (500,350)..(642,450), 55 degree
        // camera at distance .7, mirrored in x by the model-view.
        const float units=(.7f*512-depth[layer])/96.05f;
        const int cx=571-int(tx/units),cy=400-int(ty/units);
        const float bound=layer==4?(large?15.5f:14.f):layer==3?radius*.5f:tip;
        const int span=int(bound/units)+2;
        const float scale=layer==3?32.f/bound:layer==4?12.f/bound:large?.86f:.89f;
        for(int y=cy-span;y<=cy+span;y++)for(int x=cx-span;x<=cx+span;x++){
            const float X=(570.5f-x)*units-tx,Y=(399.5f-y)*units-ty;
            const float r2=X*X+Y*Y;
            if(r2>bound*bound)continue;
            const float u=cs*X+sn*Y,v=cs*Y-sn*X;
            int shade=light[layer];
            if(r2>radius*radius){
                bool inside=false;
                for(int i=0;i<teeth;i++){
                    const float axis=u*nx[i]+v*ny[i];
                    if(axis<radius-1.f||axis>tip)continue;
                    const float half=8.f+.12f*(tip-axis);
                    if(fabsf(v*nx[i]-u*ny[i])<=half){inside=true;break;}
                }
                if(!inside)continue;
                shade=shade*7/8;
            }
            const int s=int(96+u*scale)&63,t=int(96-v*scale)&63;
            const unsigned rgb=mat->data[t*64+s];
            c.dot(x,y+top,0xff000000|((((rgb&0xff00ff)*shade)>>8)&0xff00ff)|
                  ((((rgb&0xff00)*shade)>>8)&0xff00));
        }
    }
}
void loading(Canvas &c){
    c.box(0,0,640,480,black);
    c.loading();
    // 0x2600 contains 20 samples at 15 Hz, speed .1. The two tracks
    // rotate -90 and +72 degrees per sample, repeating after five and
    // four turns. Reduce the millisecond clock before conversion to float.
    const float turns=(g.tick%40000u)*(6.2831853f/40000.f);
    gear(c,false,-15*turns);
    gear(c,true,12*turns);
    if(l.page==Page::connect){
        center(c,320,369,s.status,white);
        if(!hosts.leaving)c.prompt(415,"B  Server list",gold);
    }
}
}
