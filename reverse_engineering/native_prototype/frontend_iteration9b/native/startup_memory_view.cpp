#include "startup_memory_view.hpp"
#include "generated/startup_memory_words.hpp"
#include <cstring>

namespace eqoa_frontend { namespace startup_memory {
namespace {
bool fail(DrawPlan& p,ViewBoundary why){p.boundary=why;return false;}
bool append(char* out,unsigned capacity,const char* text,DrawPlan& p){
    const auto used=std::strlen(out),added=std::strlen(text);
    if(used+added>=capacity)return fail(p,ViewBoundary::TextTooLong);
    std::memcpy(out+used,text,added+1);return true;
}
const char* get_word(const ViewServices& s,int id,DrawPlan& p){
    const auto* text=s.word?s.word(id,s.context):original_startup_word(id);
    if(!text||!*text){fail(p,ViewBoundary::MissingWord);return nullptr;}
    return text;
}
bool paragraph(char* out,unsigned size,const char* text,const char* product,DrawPlan& p){
    if(!product)return append(out,size,text,p);
    // The recovered English templates contain exactly one %S. Do not pass a
    // recovered format to the host's variadic printf or invent other formats.
    unsigned substitutions=0;
    for(unsigned i=0;text[i];++i){
        if(text[i]=='%'){
            if(text[i+1]!='S'||++substitutions!=1)return fail(p,ViewBoundary::UnsupportedFormat);
            if(!append(out,size,product,p))return false;
            ++i;
        }else {const char one[2]={text[i],0};if(!append(out,size,one,p))return false;}
    }
    return substitutions==1||fail(p,ViewBoundary::UnsupportedFormat);
}
}
const char* original_startup_word(int id){return generated_startup_word(id);}
bool make_draw_plan(const View& v,const ViewServices& s,DrawPlan& p,int cx,int cy){
    p=DrawPlan{};p.node=v.node;p.center_x=cx;p.center_y=cy;
    const auto expected=describe(v.node,v.selection,v.product_word==0x70b?2:0);
    if(!valid_node(v.node)||v.width!=expected.width||v.word_count!=expected.word_count||
       v.word_count<1||v.word_count>3||v.format_product_mask!=expected.format_product_mask||
       v.extra_rows!=expected.extra_rows||v.first_button!=expected.first_button||
       v.second_button!=expected.second_button||v.progress_bar!=expected.progress_bar||
       (v.product_word!=0x70a&&v.product_word!=0x70b))return fail(p,ViewBoundary::InvalidView);
    for(int i=0;i<v.word_count;++i)if(v.words[i]!=expected.words[i])return fail(p,ViewBoundary::InvalidView);
    const char* product=nullptr;
    if(v.format_product_mask){product=get_word(s,v.product_word,p);if(!product)return false;}
    for(int i=0;i<v.word_count;++i){
        const auto* text=get_word(s,v.words[i],p);if(!text)return false;
        if(i&&!append(p.body.text,sizeof p.body.text,"\n\n",p))return false;
        if(!paragraph(p.body.text,sizeof p.body.text,text,(v.format_product_mask&(1u<<i))?product:nullptr,p))return false;
    }
    if(!s.count_lines)return fail(p,ViewBoundary::MissingMeasurement);
    p.width=v.width;p.measured_lines=s.count_lines(p.body.text,v.width-40,256,s.context);
    if(p.measured_lines<0||p.measured_lines>256)return fail(p,ViewBoundary::InvalidMeasurement);
    p.rows=p.measured_lines+v.extra_rows;
    p.body.x=20;p.body.width=v.width-40;
    p.body.max_lines=v.node==30?256:p.measured_lines;
    p.button_count=v.first_button?(v.second_button?2:1):0;
    for(unsigned i=0;i<p.button_count;++i){
        auto& b=p.buttons[i];const auto* text=get_word(s,i?v.second_button:v.first_button,p);if(!text)return false;
        const bool selected=p.button_count==1||v.selection==int(i);
        if(selected&&!append(b.text,512,"|q",p))return false;
        if(!append(b.text,512,text,p))return false;
        if(selected&&!append(b.text,512,"|w",p))return false;
        b.x=(p.button_count==1?(v.width>>1):(v.width/3)*int(i+1))-200;
        b.row=p.measured_lines+1;b.width=400;b.max_lines=1;b.color_index=selected?1:0;
    }
    p.progress_bar=v.progress_bar;p.progress=v.progress;
    if(v.progress_bar){p.progress_x=40;p.progress_row=p.measured_lines;p.progress_width=v.width-80;}
    return true;
}
}}
