#include "scene.hpp"
#include <initializer_list>
namespace eqoa::ntgui_scene {
namespace {
struct Rect { int32_t x,y,w,h; };
bool overlap(const void*a,uint32_t an,const void*b,uint32_t bn){return uintptr_t(a)<uintptr_t(b)+bn&&uintptr_t(b)<uintptr_t(a)+an;}
class Builder {
    const Input& in;const Services& services;Workspace& out;
public:
    Builder(const Input&i,const Services&s,Workspace&o):in(i),services(s),out(o){}
    uint32_t send(Operation op,uint32_t id=0,uint32_t a=0,uint32_t b=0,uint32_t c=0,bool props=false){
        if(out.status!=Status::Ok)return 0;
        const Event event{op,id,a,b,c,props?out.properties:nullptr,props?out.count:0};uint32_t result=0;
        if(!services.call(services.context,event,result)&&out.status==Status::Ok)out.status=Status::ServiceFailure;
        return out.status==Status::Ok?result:0;
    }
    void reset(){out.count=0;}
    void scalar(uint32_t key,uint64_t value){auto&p=out.properties[out.count++];p={};p.key=key;p.value=value;}
    void color(uint32_t key,const Color& value){auto&p=out.properties[out.count++];p={};p.key=key;p.is_color=1;p.color=value;}
    void rect(Rect r){scalar(8,uint64_t(int64_t(r.x)));scalar(10,uint64_t(int64_t(r.y)));scalar(13,uint64_t(int64_t(r.w)));scalar(15,uint64_t(int64_t(r.h)));}
    void zeros(){for(uint32_t k:{0x43U,0x44U,0x45U,0x46U,0x3bU,0x3dU,0x3fU,0x41U})scalar(k,0);}
    uint32_t create(uint32_t factory,uint32_t parent,uint32_t name){
        const auto id=send(Operation::Create,0,factory,parent,name,true);
        if(out.status==Status::Ok&&!id)out.status=Status::InvalidHandle;
        send(Operation::Tail,id);return id;
    }
    uint32_t shell(uint32_t parent,Rect r){reset();rect(r);scalar(0x14,0);color(0x12,{});color(0x16,{});scalar(0x1a,1);return create(0x1513b4,parent,0x4f8eb0);}
    void decorations(uint32_t parent,Rect r){
        // These are the only two heights in the source initial constructor;
        // original software-double0.6 truncation yields15 and16 respectively.
        const int32_t upper=r.h==26?15:16;
        for(uint32_t i=0;i<4&&out.status==Status::Ok;++i){
            Rect part=r;if(i==0)part.h=upper;if(i==1){part.y+=upper;part.h-=upper;}if(i==2)part.h=2;if(i==3){part.y+=part.h-2;part.h=2;}
            reset();rect(part);scalar(0x14,0);scalar(0x1a,1);color(0x12,in.decoration[i]);scalar(0x47,0);zeros();if(i<2)scalar(0x11,0);
            create(0x166958,parent,0x4f8ea0);
        }
    }
    uint32_t button(uint32_t parent,Rect r,uint32_t style,uint32_t align,uint32_t pad,uint32_t text,uint32_t scale,bool decorated){
        reset();rect(r);scalar(0xd4,1);scalar(0xcd,align);scalar(0xce,1);
        for(uint32_t k:{0x43U,0x44U,0x45U,0x46U,0x14U,0x63U,0x5eU,0x47U,0x3bU,0x3dU,0x3fU,0x41U})scalar(k,0);
        scalar(0x1a,1);scalar(0x11,style);scalar(0x13,0);scalar(0xd6,0x4f8e00);color(0x61,{});color(0x65,in.text);
        if(style==1){color(0x5c,in.pressed);color(0x60,in.text);}
        if(text){scalar(0x66,text);scalar(0xc7,scale);scalar(0xc9,pad);}
        const auto id=create(0x161d24,parent,0x4f8e00);if(decorated)decorations(parent,r);return id;
    }
    void run(){
        auto&h=out.handles;const auto title_text=send(Operation::Dictionary,0,0x8e);
        const auto screen=shell(in.root,{0,75,640,298});send(Operation::Hide,screen);
        h.title=button(screen,{180,10,280,26},0,1,0,title_text,in.title_scale,true);h.screen=screen;
        for(uint32_t i=0;i<4&&out.status==Status::Ok;++i){
            h.row[i]=shell(h.screen,{144,64+44*int32_t(i),352,40});
            h.action[i]=button(h.row[i],{16,6,320,28},1,1,0,0x4fc6c0,0,false);
            h.label_shell[i]=shell(h.row[i],{16,6,320,28});
            reset();scalar(0x11,0);send(Operation::Properties,h.label_shell[i],0,0,0,true);
            const auto text=send(Operation::Dictionary,0,0x8f+i);
            h.label[i]=button(h.label_shell[i],{0,0,320,28},1,0,20,text,in.body_scale,true);
            send(Operation::RegisterEvent,h.action[i],0x58,0x136e68,i);
            send(Operation::RegisterEvent,h.action[i],6,0x136d68,i);
            send(Operation::RegisterEvent,h.action[i],7,0x136d30,i);
            const auto help=send(Operation::Dictionary,0,((in.flags&4)?0x97:0x93)+i);
            send(Operation::Help,h.action[i],help);
        }
        if(out.status!=Status::Ok)return;
        h.auxiliary=shell(in.root,{0,0,320,28});
        h.auxiliary_label=button(h.auxiliary,{0,0,320,28},1,0,20,0x4fc6c0,in.body_scale,true);
        send(Operation::Hide,h.auxiliary);send(Operation::HideCommonHelpers);
    }
};
}
Status construct(const Input& input,const Services& services,Workspace& output){
    if(overlap(&input,sizeof input,&output,sizeof output)||overlap(&services,sizeof services,&output,sizeof output))return Status::InvalidOwnedInput;
    if(output.status!=Status::Ok)return output.status;
    if(output.busy){output.status=Status::Reentrant;return output.status;}
    if(output.started)return Status::AlreadyStarted;
    if(!input.root||!services.call)return Status::InvalidService;
    output.busy=true;output.started=true;
    Builder builder(input,services,output);builder.run();output.busy=false;return output.status;
}
}
