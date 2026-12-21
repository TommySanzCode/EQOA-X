#pragma once
#include <cstddef>
#include <cstdint>
#include "../widget_properties_native/properties.hpp"

namespace eqoa::ntgui_bitmap_factory {
using Property=ntgui_properties::Property;
enum class Fault:uint32_t { Ok, InvalidOwnedInput, UnknownClass, MissingService,
    ServiceFailure, UnsupportedProperty, RegistryFull, DepthLimit, Reentrant,
    InvalidClassMetadata, AlreadyBound };
struct Object { uint32_t id=0; uint8_t* data=nullptr; size_t bytes=0; };
struct Name { const uint8_t* data=nullptr; size_t bytes=0; };
struct Request { uint32_t class_id=0,parent=0; Name name{};
    const Property* properties=nullptr; size_t count=0; };
class Factory;
struct Services {
    void* user=nullptr;
    // This resource service must perform/own the actual Core 14d314 global
    // initialization. A missing or unsuccessful resource is a native boundary.
    bool (*resource)(void*,uint32_t entry)=nullptr;
    // Allocation owns its memory permanently until the caller explicitly tears
    // down the complete object graph. Returning id=0 is ORIGINAL allocation
    // failure, distinct from false (a native service failure). No implicit free.
    bool (*allocate)(void*,uint32_t bytes,Object&)=nullptr;
    bool (*allocation_error)(void*,uint32_t original_message)=nullptr;
    // Concrete class bodies are real services, not fabricated defaults. Only a
    // hook may synchronously use create_child(), matching original private
    // pane/label factory calls. Inputs remain borrowed until it returns.
    bool (*hook)(void*,Factory&,uint32_t entry,Object,const Request&)=nullptr;
    // Resolve the LIVE parent's class +c0 method without initializing a class:
    // original 14c3b8 reads it directly. Used only for non-local parent handles.
    bool (*parent_method)(void*,uint32_t parent,uint32_t& method)=nullptr;
    bool (*attach)(void*,uint32_t entry,uint32_t parent,Object child)=nullptr;
};
constexpr size_t class_count=9, object_capacity=128, depth_capacity=8;
struct ClassImage { uint32_t words[84]; };
struct Frame { Request request{}; size_t chain[9]{}; size_t length=0; Object object{}; };
// Borrowed fixed storage. Callers must not mutate these control records while
// bound. Actual object images belong to the allocating service and may be
// changed by their real hooks. Failed prefixes and children remain registered.
struct Storage { ClassImage classes[class_count]; Frame frames[depth_capacity];
    Object objects[object_capacity]; size_t count=0,depth=0; };
class Factory {
public:
    Fault bind(Storage&,const Services&) noexcept;
    Fault construct(const Request&,uint32_t& result) noexcept;
    Fault create_child(const Request&,uint32_t& result) noexcept;
    Fault fault() const noexcept { return fault_; }
    const Storage* storage() const noexcept { return storage_; }
    Object find(uint32_t id) const noexcept;
private:
    Storage* storage_=nullptr; Services services_{}; Fault fault_=Fault::Ok;
    bool active_=false,child_allowed_=false;
    Fault fail(Fault) noexcept;
    bool accept(bool) noexcept;
    bool input(const Request&,const uint32_t&) noexcept;
    bool protected_span(const void*,size_t,bool objects=true) const noexcept;
    bool allocation(const Object&,const Request&,const uint32_t&) const noexcept;
    bool initialize(size_t) noexcept;
    bool inherit(size_t,size_t) noexcept;
    bool call_hook(uint32_t,Frame&) noexcept;
    bool run(const Request&,uint32_t&) noexcept;
    bool attach(Object,uint32_t) noexcept;
};
}
