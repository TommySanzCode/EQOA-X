#include "label.hpp"
#include <cstring>
namespace eqoa::ntgui_text_draw {
Status label_requests(const Label& label,bool limited,Batch& output){
    if(uintptr_t(&label)<uintptr_t(&output)+sizeof output&&uintptr_t(&output)<uintptr_t(&label)+sizeof label)return Status::InvalidOwnedInput;
    Batch result;
    if(label.has_text){
        if(!limited||label.byte_limit){
            auto& call=result.calls[result.count++];
            call.request={label.scale,label.pen_x,label.pen_y,label.spacing,0,limited?label.byte_limit-1:0x7fffffff};
        }
        if(limited&&label.truncated&&label.has_ellipsis){
            auto& call=result.calls[result.count++];call.buffer=Buffer::Ellipsis;
            const uint32_t x=uint32_t(label.x)+uint32_t(label.bias)+uint32_t(label.width)-uint32_t(label.border)-uint32_t(label.pad_x)-uint32_t(label.right)-uint32_t(label.ellipsis_width);
            int32_t signed_x;std::memcpy(&signed_x,&x,4);
            call.request={label.scale,signed_x,label.pen_y,label.spacing,0,0x7fffffff};
        }
    }
    output=result;return Status::Ok;
}
}
