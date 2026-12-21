#pragma once
#include <cstdint>
namespace eqoa::ntgui_scene {
enum class Status:uint32_t { Ok, InvalidOwnedInput, InvalidService, ServiceFailure, InvalidHandle, Reentrant, AlreadyStarted };
enum class Operation:uint32_t { Create, Dictionary, Tail, Hide, Properties, RegisterEvent, Help, HideCommonHelpers };
struct Color { uint8_t bytes[16]{}; };
struct Property { uint32_t key=0,is_color=0;uint64_t value=0;Color color; };
struct Event {
    Operation operation=Operation::Create;
    uint32_t id=0,a=0,b=0,c=0;
    const Property* properties=nullptr;uint32_t property_count=0;
};
// Callback result supplies Create and Dictionary handles. All handles,
// factory IDs, name IDs and pointer-valued properties are opaque resource IDs,
// never host memory addresses. Consume/copy borrowed properties synchronously.
struct Services { void* context=nullptr;bool(*call)(void*,const Event&,uint32_t& result)=nullptr; };
struct Input {
    uint32_t root=0,flags=0,body_scale=0x3f2e147a,title_scale=0x3f1930bd;
    Color text,pressed,decoration[4];
};
struct Handles {
    uint32_t screen=0,title=0,label_shell[4]{},row[4]{},action[4]{},label[4]{},auxiliary=0,auxiliary_label=0;
};
// Borrowed construction workspace; no allocation or large automatic arrays.
// The caller must retain it and must not mutate it from a service callback.
struct Workspace {
    Property properties[32];uint32_t count=0;
    Handles handles;Status status=Status::Ok;bool busy=false,started=false;
};
// Executes the original initial constructor's ordered factory/property/event
// requests. Actual widget allocation, private children and drawing are services.
// Single use; first failure is sticky and no side-effect prefix is replayed.
Status construct(const Input&,const Services&,Workspace&);
}
