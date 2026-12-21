#pragma once
#include "../bitmap_factory_native/factory.hpp"
namespace eqoa::ntgui_bitmap_factory {
// Actual Core 14d3a4 and Button 161dbc middle-hook state/request translation.
// GS packet construction and each real nested factory call remain services.
struct ChildServices {
    void* user=nullptr;
    bool (*packet)(void*,uint32_t entry,Object)=nullptr;
    bool (*create)(void*,const Request&,uint32_t& child)=nullptr;
};
struct ChildFrame { Object object{};Property properties[23]{}; };
struct ChildStorage { ChildFrame frames[depth_capacity];size_t depth=0; };
class Children {
public:
    Fault bind(ChildStorage&,const ChildServices&) noexcept;
    Fault run(uint32_t entry,Object,uint32_t display_width,uint32_t display_height) noexcept;
    Fault fault() const noexcept{return fault_;}
private:
    ChildStorage* storage_=nullptr;ChildServices services_{};
    Fault fault_=Fault::Ok;bool active_=false,nested_allowed_=false;
    Fault fail(Fault) noexcept;
    bool create(ChildFrame&,uint32_t class_id,size_t count,size_t result_offset) noexcept;
    bool core(ChildFrame&,uint32_t,uint32_t) noexcept;
    bool button(ChildFrame&) noexcept;
};
}
