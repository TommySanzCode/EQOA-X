// Adapt the recovered 640 x 448 character panels to the Xbox's centered
// viewport. The camera owns [358,620) x [64,412) in a 640 x 480 scanout.
// The surrounding rails, studs and empty-slot plate use the original atlas.
namespace portraits {
constexpr int x0=358,y0=64,x1=620,y1=412;
struct State {
    Page page;
    unsigned cursor,count,index,step,phase,edit;
    Create draft;
    unsigned steps[8],race_count,option_count,original_count,offered_job;
    Character list[MAX_CHARS];
};
alignas(64) unsigned panel[480][640];
State prior{};
bool valid;

void render(unsigned *pixels,unsigned stride,bool live){
    State current{};
    current.page=l.page;
    current.cursor=l.cursor;
    if(l.page==Page::create){
        current.index=g.race_index;
        current.step=l.which;
        current.phase=creation_ui::animation_phase();
        current.edit=creation_ui::caret*2+creation_ui::upper;
        current.draft=g.draft;
        memcpy(current.steps,g.steps,sizeof current.steps);
        current.race_count=s.race_count;current.option_count=s.option_count;
        current.original_count=s.original_count;current.offered_job=s.totem.id;
    }else{
        current.count=s.character_count<MAX_CHARS?s.character_count:MAX_CHARS;
        memcpy(current.list,s.characters,current.count*sizeof(Character));
    }
    // Most of the screen is constant while the camera circles. Do all
    // small alpha reads in cached RAM and stream only the finished border
    // to the Xbox. Never read the GPU's surface for character menu text.
    if(!valid || memcmp(&prior,&current,sizeof current)){
        Canvas layer{panel[0],640};
        if(l.page==Page::create)draw_create(layer);else roster_ui::draw(layer);
        prior=current;
        valid=true;
    }
    for(int y=0;y<480;++y){
        unsigned *line=pixels+y*stride;
        if(!live||y<y0||y>=y1)memcpy(line,panel[y],640*4);
        else{
            memcpy(line,panel[y],x0*4);
            memcpy(line+x1,panel[y]+x1,(640-x1)*4);
        }
    }
}
}

// CLIENT VIWndServerSelect::Draw at 0x004dc8f8, 12 visible rows.
// Build 05 supplies offered names only. No invented host recommendation.
void draw_shards(Canvas &c,bool waiting=false){
    using namespace lobby_ui;
    piece(c,32,0,0,640,448);
    paper(c,70,64,500,320,word(940));
    label(c,116,100,word(509),black);
    label(c,389,100,word(803),black);
    outline(c,106,120,428,208);
    const bool fetching=waiting&&l.which!=1;
    const unsigned n=fetching?0:world_order.count;
    const unsigned first=n?world_order.first:0;
    piece(c,81,530,120);piece(c,82,530,132,13,183);piece(c,83,530,315);
    const int scroll=n>WorldOrder::page?int(first*193/(n-WorldOrder::page)):0;
    piece(c,84,529,120+scroll);
    for(unsigned i=first;i<n&&i<first+WorldOrder::page;i++){
        const int y=117+17*(i-first);
        const char *name=s.shards[world_order.order[i]].name;
        unsigned color=i==l.cursor?blue:black;
        if(i==l.cursor)piece(c,89,110,y+5);
        world_name(c,y,name,color,i==l.cursor,world_order.focus);
        label(c,389,y,word(*name?1608:1605),color,530);
    }
    if(!n&&!fetching)label(c,128,123,word(1606),black,522);
    mark(c,110,341,'A',word(212));mark(c,203,341,'B',word(217));
    if(waiting){
        paper(c,155,175,330,99,word(271));
        progress(c,195,211,252,word(fetching?938:939));
    }
}
