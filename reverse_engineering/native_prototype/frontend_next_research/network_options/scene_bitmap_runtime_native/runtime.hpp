#pragma once
#include "../bitmap_factory_native/factory.hpp"
#include "children.hpp"
#include "../root_class_native/root.hpp"
#include "../widget_hooks_native/hooks.hpp"
#include "../widget_packets_native/packets.hpp"
#include "../live_geometry_native/geometry.hpp"
#include "../core_resources_native/resources.hpp"
#include "../label_lifecycle_native/font_measure.hpp"
#include "../hierarchy_links_native/links.hpp"
#include "../property_transaction_native/transaction.hpp"
#include "../composite_property_native/properties.hpp"
#include "../button_property_native/properties.hpp"
#include "../common_controls_native/controls.hpp"
namespace eqoa::ntgui_scene_bitmap {
using Word=std::uint32_t;using Object=ntgui_bitmap_factory::Object;
enum class Fault:Word {Ok,InvalidStorage,AlreadyBound,ResourceFailure,AllocationExhausted,UnsupportedHook,UnsupportedMethod,UnsupportedCallbacks,UnknownClass,UnknownParent,ComponentFailure,MissingTextResource,MissingFont,ArithmeticBoundary};
struct Failure {Fault fault=Fault::Ok;Word entry=0,object=0,component_status=0;};
struct Resource {Word id=0;const std::uint8_t* data=nullptr;std::size_t bytes=0;};
struct OwnedString {ntgui_label::String image{};bool live=false;};
// Stable retained storage. The arena is caller-owned, zero-initialized by this
// platform allocator per allocated span, and must not overlap this owner.
// A zero-result allocation is original exhaustion; its original error message
// is recorded, and no created prefix is replayed or automatically destroyed.
struct Storage {
 ntgui_bitmap_factory::Storage factory;ntgui_bitmap_factory::ChildStorage children;
 ntgui_packets::Index index;ntgui_packets::State packets;
 Word core_guard=0,core_table[eqoa_core_resources::TableWords]{};
 std::uint8_t* arena=nullptr;std::size_t arena_bytes=0,arena_used=0;
 Word allocations=0,packet_allocations=0,resource_calls=0,hooks=0,methods=0;
 OwnedString strings[256]{};Word string_count=0,strings_released=0;
 ntgui_text_draw::State text_state{};
 Object list_nodes[128]{};Word list_count=0;
 ntgui_links::Node link_scratch[130]{};
 Word geometry_globals[11]{}; //502ed4..502efc; original type IDs and live clock.
 struct PropertyFrame {ntgui_property_transaction::State state{};Object allocation{};ntgui_button_property::State button{};};
 PropertyFrame property_frames[8]{};Word property_depth=0,property_calls=0,property_allocations=0,property_releases=0,property_rollbacks=0;
 Object callback_objects[128]{};Word callback_count=0,registrations=0;
 ntgui_callbacks::Node callback_scratch[129]{};ntgui_callbacks::Frame callback_frames[8]{};
 Word common_globals[4]{};bool common_ready=false;ntgui_common_controls::State common_state{};
};
class Runtime {
public:
 Fault bind(Storage&,std::uint8_t*arena,std::size_t bytes,Word width,Word height) noexcept;
 Fault construct(const ntgui_bitmap_factory::Request&,Word& result) noexcept;
 // Supply the actual selected NTGUI PF collection, original source-address
 // resource spans and original shared font/cache state before construction.
 // All bytes remain borrowed and immutable for the owner's entire lifetime.
 Fault text_resources(network_font_native::Bytes,const Resource*,std::size_t,const ntgui_text_draw::State&) noexcept;
 // Execute an original method on an existing retained object. Missing services
 // preserve the exact completed prefix and latch the first error.
 Fault execute(Word entry,Word object,const Word*arguments,std::size_t count) noexcept;
 Fault properties(Word object,const ntgui_bitmap_factory::Property*,std::size_t,std::uint64_t& result) noexcept;
 Fault register_event(Word object,Word event,Word function,std::uint64_t user_data,Word& result) noexcept;
 Fault bind_help(Word object,Word text) noexcept;
 Fault opacity(Word object,std::uint64_t value) noexcept;
 Fault bind_common_helpers(const Word(&handles)[4]) noexcept;
 bool common_bound()const noexcept{return storage_&&storage_->common_ready;}
 Fault hide_common_helpers() noexcept;
 // Passive verification only: observers inspect canonical bytes and must not
 // mutate state or call this runtime. They never provide game-service results.
 void observe_common(void*user,void(*capture)(void*,Word,const Storage&) noexcept) noexcept {observation_user_=user;observation_=capture;}
 const Failure& failure()const noexcept{return failure_;}
 Object find(Word id)const noexcept{return factory_.find(id);}
 const Storage* storage()const noexcept{return storage_;}
private:
 Storage* storage_=nullptr;ntgui_bitmap_factory::Factory factory_;ntgui_bitmap_factory::Children children_;
 ntgui_widget_hooks::Display display_{};Failure failure_{};
 network_font_native::Bytes font_{};Resource resources_[16]{};std::size_t resource_count_=0;
 Word service_depth_=0;
 void*observation_user_=nullptr;void(*observation_)(void*,Word,const Storage&) noexcept=nullptr;
 bool fail(Fault,Word entry=0,Word object=0,Word status=0) noexcept;
 bool method(Word klass,Word slot,Word&) noexcept;
 bool packet(Word,Object) noexcept;
 bool hook(Word,Object) noexcept;
 bool call(Word,Object) noexcept;
 bool attach(Word,Word,Object) noexcept;
 bool geometry(Word,Word,Word=0,Word=0) noexcept;
 bool root(Word,Word) noexcept;
 bool tail(Word) noexcept;
 static bool root_release_cb(void*,Word);
 bool invoke(Word,Word,const Word*,std::size_t) noexcept;
 bool visibility(Object) noexcept;
 bool composite(Word,bool&) noexcept;
 std::uint8_t* field(Word,std::size_t) noexcept;
 static bool geometry_invoke_cb(void*,Word,Word,const Word*,std::size_t);
 static bool geometry_parent_cb(void*,Word,Word,Word);
 static bool geometry_insert_cb(void*,Word,Word,Word&);
 static bool link_allocate_cb(void*,Word,Word&);
 static bool resource_cb(void*,Word);
 static bool allocate_cb(void*,Word,Object&);
 static bool allocation_error_cb(void*,Word);
 static bool hook_cb(void*,ntgui_bitmap_factory::Factory&,Word,Object,const ntgui_bitmap_factory::Request&);
 static bool parent_cb(void*,Word,Word&);
 static bool attach_cb(void*,Word,Word,Object);
 static bool packet_cb(void*,Word,Object);
 static bool child_cb(void*,const ntgui_bitmap_factory::Request&,Word&);
 static bool index_cb(void*,Word,Word&,std::uint8_t*);
 static bool hooks_packet_cb(void*,Word,ntgui_widget_hooks::Object);
 static bool hooks_resolve_cb(void*,Word,Word,Word&);
 static bool hooks_call_cb(void*,Word,ntgui_widget_hooks::Object);
 static bool hooks_callbacks_cb(void*,Word,ntgui_widget_hooks::Object,Word);
 static bool label_resolve_cb(void*,Word,ntgui_label::String&);
 static bool label_allocate_cb(void*,Word,ntgui_label::String&);
 static bool label_release_cb(void*,Word);
 static bool label_token_cb(void*,Word&);
 static bool label_info_cb(void*,ntgui_label::Span);
 static bool label_measure_cb(void*,Word,Word,Word,Word(&)[4]);
 static bool property_method_cb(void*,Word,Word,Word&);
 static bool property_allocate_cb(void*,Word,ntgui_property_transaction::Object&);
 static bool property_error_cb(void*,Word);
 static bool property_apply_cb(void*,Word,ntgui_property_transaction::Object,const ntgui_properties::Property*,std::size_t);
 static bool property_notify_cb(void*,Word,ntgui_property_transaction::Object,ntgui_property_transaction::Object,ntgui_property_transaction::Object,const ntgui_properties::Property*,std::size_t,std::uint64_t&);
 static bool property_release_cb(void*,ntgui_property_transaction::Object);
 static bool property_resolve_cb(void*,ntgui_property_lifecycle::Object,Word,Word&);
 static bool property_invoke_cb(void*,Word,ntgui_property_lifecycle::Object,const ntgui_property_lifecycle::Arguments&);
 static bool button_parent_cb(void*,ntgui_button_property::Object,ntgui_button_property::Object,ntgui_button_property::Object,std::uint64_t&);
 static bool button_invoke_cb(void*,Word,Word);
 static bool button_properties_cb(void*,Word,const ntgui_properties::Property*,std::size_t);
 bool set_opacity(Word,std::uint64_t);
 static bool common_properties_cb(void*,Word,std::uint64_t);
 static bool common_opacity_cb(void*,Word,std::uint64_t);
};
}
