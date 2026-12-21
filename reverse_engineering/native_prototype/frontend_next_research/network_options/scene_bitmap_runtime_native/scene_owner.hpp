#pragma once
#include "runtime.hpp"
#include "../scene_construction_native/scene.hpp"
namespace eqoa::ntgui_scene_bitmap {
enum class SceneFault:Word {Ok,InvalidInput,MissingResource,RuntimeFailure,UnsupportedService,TraceExhausted};
struct SceneResources {const Resource*spans=nullptr;std::size_t count=0;Word dictionary=0;};
struct SceneEvent {Word operation=0,id=0,a=0,b=0,c=0,result=0,completed=0,property_first=0,property_count=0;};
struct SceneState {
 ntgui_scene::Workspace construction{};ntgui_bitmap_factory::Property properties[32]{};
 SceneEvent events[128]{};Word calls=0;SceneFault fault=SceneFault::Ok;Word failed_entry=0;
 ntgui_scene::Property property_trace[1536]{};Word property_count=0;
};
// Compose the frozen original constructor with actual retained Factory,
// dictionary byte lookup, list-tail movement and show/hide services.
// Property transactions and event/help registration use the retained owner.
// Missing common-helper owners stop at their exact first
// source call; later nodes are never synthesized. Immutable source resources,
// source theme/font selection and an already constructed root are supplied by
// their owners, rather than fabricated by this component.
SceneFault construct_scene(Runtime&,const ntgui_scene::Input&,const SceneResources&,SceneState&) noexcept;
}
