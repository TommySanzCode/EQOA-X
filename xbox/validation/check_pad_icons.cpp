// Desktop test using the shipping glyphs, Canvas, pitch and button data.
#include "interface.hpp"
#include <cassert>
#include <algorithm>

namespace {
constexpr unsigned pitch=648,rows=480,guard=0x12345678;
unsigned frame[(rows+2)*pitch];
unsigned reference[rows*pitch];
ui::Canvas canvas{frame+pitch,pitch};
ui::Canvas expected_text{reference,pitch};

void reset(){
    std::fill_n(frame,(rows+2)*pitch,guard);
}

void bounds(){
    for(unsigned i=0;i<pitch;++i){
        assert(frame[i]==guard);
        assert(frame[(rows+1)*pitch+i]==guard);
    }
    for(unsigned j=0;j<rows;++j)for(unsigned i=640;i<pitch;++i)
        assert(canvas.pixels[j*pitch+i]==guard);
}

int width(const char *text){
    return canvas.legend(text,0,0,ui::ivory,false);
}

void fits(const char *text,int x,int left,int right){
    const int w=width(text);
    const int pos=x-w/2;
    if(pos<left||pos+w>right){
        fprintf(stderr,"'%s' spans %d to %d, allowed %d to %d\n",text,pos,pos+w,left,right);
        assert(false);
    }
    assert(canvas.legend(text,pos,30,ui::ivory,true)==w);
}

void check_literal(const char *token){
    reset();
    std::fill_n(reference,rows*pitch,guard);
    canvas.text(10,19,token,ui::ivory);
    int x=10;
    for(auto p=token;*p;++p){
        const auto &g=ui::glyphs[(unsigned char)*p];
        for(int j=0;j<g.h;++j)for(int i=0;i<g.w;++i)
            expected_text.blend(x+i,19+j,ui::ivory,ui::font_pixels[(g.y+j)*ui::font_stride+g.x+i]);
        x+=g.advance;
    }
    assert(!memcmp(canvas.pixels,reference,sizeof reference));
    bounds();
}
}

int main(){
    static_assert(sizeof(unsigned)==4 && PAD_ICON_SIZE==17 && PAD_ICON_COUNT==19);
    constexpr const char *tokens[]={"A","B","X","Y","Start","[Back]","White","Black",
        "LT","RT","D-pad","Up","Down","Left","Right","LS","RS","L3","R3"};
    static_assert(sizeof(tokens)/sizeof(*tokens)==PAD_ICON_COUNT);
    assert(!pad_icon(PAD_ICON_COUNT)&&!pad_icon(~0u));
    for(unsigned id=0;id<PAD_ICON_COUNT;++id){
        reset();
        const char *key=tokens[id];
        assert(canvas.legend_key(key,strlen(key))==id);
        assert(width(key)==PAD_ICON_SIZE+1);
        for(auto pixel:frame)assert(pixel==guard);
        auto art=pad_icon(id);
        for(unsigned prev=0;prev<id;++prev)
            assert(memcmp(art,pad_icon(prev),sizeof(unsigned)*PAD_ICON_SIZE*PAD_ICON_SIZE));
        canvas.legend(key,10,19,ui::ivory,true);
        int solid=0,clear=0,edge=0;
        for(int y=0;y<PAD_ICON_SIZE;++y)for(int x=0;x<PAD_ICON_SIZE;++x){
            const unsigned pixel=art[y*PAD_ICON_SIZE+x];
            const unsigned rendered=canvas.pixels[(20+y)*pitch+10+x];
            if(!(pixel>>24)){++clear;assert(rendered==guard);}
            else if((pixel>>24)>=250){++solid;assert(rendered==(pixel|0xff000000u));}
            else{
                ++edge;
                const unsigned alpha=pixel>>24,remaining=256-alpha;
                unsigned expected=(alpha+(guard>>24)*remaining/256)<<24;
                for(int shift=0;shift<24;shift+=8)
                    expected|=(((guard>>shift&255)*remaining+(pixel>>shift&255)*alpha)/256)<<shift;
                assert(rendered==expected);
            }
        }
        assert(solid&&edge&&clear);
        if(id<=PAD_ICON_Y){
            canvas.pad_button(100,20,*key);
            for(int j=0;j<PAD_ICON_SIZE;++j){
                auto row=canvas.pixels+(20+j)*pitch;
                assert(!memcmp(row+100,row+10,PAD_ICON_SIZE*sizeof(unsigned)));
            }
        }
        canvas.draw_pad(-5,-5,id);
        canvas.draw_pad(630,478,id);
        bounds();
        check_literal(key);
    }
    reset();
    canvas.pad_button(20,20,'?');
    for(auto pixel:frame)assert(pixel==guard);
    assert(width("B  Back")==18+canvas.width("  Back"));
    const char *plain="Back Able Starting RTx AB Leftover SLY Whitefish Button";
    assert(width(plain)==canvas.width(plain));
    fits("Start  Sign in",320,228,412);
    fits("Start  Create",427,350,505);
    fits("A  Enter     X  Erase     Y  Shift     Start  Done",320,60,580);
    fits("LS  Pan     Press L3  Center     LT / RT  Zoom     [Back]  Find pin",320,46,594);
    fits("Press R3  Filter",518,444,591);
    fits("Hold [Back]  Inspect",535,433,629);
    fits("Black  Replace",539,462,621);
    fits("Left / Right  Slot",551,464,637);
    fits("Left / Right  Change    Start  Save    B  Cancel",320,72,568);
    bounds();
    puts("19 button mappings and alpha checks, clip guards, literal text and 9 prompt fits passed");
}
