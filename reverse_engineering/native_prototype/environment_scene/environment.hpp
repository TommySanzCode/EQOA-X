#ifndef EQOA_ENVIRONMENT_SCENE_HPP
#define EQOA_ENVIRONMENT_SCENE_HPP
#include "../movement_commit/movement_commit.hpp"
#include <cstddef>
#include <cmath>
namespace eqoa_environment {
using Vec3=eqoa_movement_fit::Vec3;
struct Node {Vec3 normal;float distance;std::uint32_t front,back;};
struct Leaf {std::int32_t room;std::uint32_t flags;};
struct Zone {const Node* nodes;std::size_t node_count;const Leaf* leaves;std::size_t leaf_count;};
struct World {const Node* nodes;std::size_t node_count;const std::int32_t* leaves;std::size_t leaf_count;const Zone* zones;std::size_t zone_count;};
struct Ray {
    Vec3 start,end,direction;float length,inverse_length;
    std::uint32_t mask,last_flags,first;float time;
};
static_assert(sizeof(Node)==24&&sizeof(Leaf)==8&&sizeof(Ray)==60,"authored field projections");
struct Location {bool supported=false;std::int32_t original_return=0,zone=-1,leaf=-1,room=-1;std::uint32_t flags=0;};
struct QueryResult {bool supported=true,transition=false;unsigned nodes=0,leaves=0,callbacks=0;};
inline float dot(Vec3 a,Vec3 b){return (a.x*b.x+a.y*b.y)+a.z*b.z;}
inline float plane(const Node& n,Vec3 p){return eqoa_environment::dot(p,n.normal)+n.distance;}
inline bool valid(Vec3 p){return std::isfinite(p.x)&&std::isfinite(p.y)&&std::isfinite(p.z);}
inline std::int32_t find(const Node* nodes,std::size_t count,std::size_t leaf_count,Vec3 p){
    std::uint32_t index=0;if(!count)return leaf_count?0:-1;
    // This bound rejects malformed/cyclic supplied trees, not original inputs.
    for(std::size_t n=0;n<=count;++n){
        if(index&0x40000000u){index&=0x0fffffffu;return index<leaf_count?static_cast<std::int32_t>(index):-1;}
        if(index>=count||!nodes)return -1;
        const auto& node=nodes[index];const float d=plane(node,p);if(!std::isfinite(d))return -1;
        index=0.0f<=d?node.front:node.back;
    }
    return -1;
}
inline Location locate(const World& world,Vec3 p){
    Location r{};if(!valid(p))return r;
    const auto outer=find(world.nodes,world.node_count,world.leaf_count,p);
    if(outer<0||!world.leaves)return r;
    r.zone=world.leaves[outer];if(r.zone<0||std::size_t(r.zone)>=world.zone_count||!world.zones)return r;
    const auto& z=world.zones[r.zone];r.leaf=find(z.nodes,z.node_count,z.leaf_count,p);
    if(r.leaf<0||!z.leaves)return r;
    r.room=z.leaves[r.leaf].room;r.flags=z.leaves[r.leaf].flags;r.supported=true;return r;
}
inline bool initialize(Ray& ray,Vec3 start,Vec3 end,std::uint32_t mask){
    if(!valid(start)||!valid(end))return false;
    ray.start=start;ray.end=end;ray.direction={end.x-start.x,end.y-start.y,end.z-start.z};
    const float squared=eqoa_environment::dot(ray.direction,ray.direction);ray.length=std::sqrt(squared);
    ray.inverse_length=ray.length==0.0f?0.0f:1.0f/ray.length;
    if(squared!=0.0f){ray.direction.x=ray.direction.x*ray.inverse_length;ray.direction.z=ray.direction.z*ray.inverse_length;ray.direction.y=ray.direction.y*ray.inverse_length;}
    ray.mask=mask;ray.first=1;ray.time=1.0f;ray.last_flags=0;
    return valid(ray.direction)&&std::isfinite(ray.length)&&std::isfinite(ray.inverse_length);
}
inline bool leaf(Ray& ray,const Leaf& leaf,Vec3 point,QueryResult& out){
    ++out.leaves;const auto flags=leaf.flags&ray.mask;
    if(ray.first!=0||ray.last_flags!=flags){
        const float time=(eqoa_environment::dot(point,ray.direction)-eqoa_environment::dot(ray.start,ray.direction))*ray.inverse_length;
        if(!std::isfinite(time)){out.supported=false;return false;}
        ++out.callbacks;const bool hit=ray.first==0;
        if(hit)ray.time=time;
        ray.last_flags=flags;ray.first=0;return hit;
    }
    return false;
}
// Original near-to-far recursive BSP walk; no sphere radius margin or room
// collision list is involved. The supplied loaded tree owns environment flags.
inline bool traverse(const World& world,const Zone* zone,std::uint32_t index,Ray& ray,Vec3 a,Vec3 b,QueryResult& out,unsigned depth=0){
    if(depth>=256){out.supported=false;return false;}
    if(index&0xf0000000u){
        if(index&0x40000000u){
            index&=0x0fffffffu;
            if(zone){if(index>=zone->leaf_count||!zone->leaves){out.supported=false;return false;}return leaf(ray,zone->leaves[index],a,out);}
            if(index>=world.leaf_count||!world.leaves){out.supported=false;return false;}
            const auto i=world.leaves[index];if(i<0||std::size_t(i)>=world.zone_count||!world.zones){out.supported=false;return false;}
            const auto& z=world.zones[i];return traverse(world,&z,z.node_count?0:0x40000000u,ray,a,b,out,depth+1);
        }
        index&=0x0fffffffu;
    }
    const auto nodes=zone?zone->nodes:world.nodes;const auto count=zone?zone->node_count:world.node_count;
    if(index>=count||!nodes){out.supported=false;return false;}
    ++out.nodes;const auto& n=nodes[index];const float da=plane(n,a),db=plane(n,b);
    if(!std::isfinite(da)||!std::isfinite(db)){out.supported=false;return false;}
    if(da<0.0f||db<0.0f){
        if(0.0f<da||0.0f<db){
            const float denominator=da-db;if(!std::isfinite(denominator)){out.supported=false;return false;}
            const float t=da/denominator;const Vec3 split{(b.x-a.x)*t+a.x,(b.y-a.y)*t+a.y,(b.z-a.z)*t+a.z};
            if(!valid(split)){out.supported=false;return false;}
            const auto near=0.0f<da?n.front:n.back,far=0.0f<da?n.back:n.front;
            const bool hit=traverse(world,zone,near,ray,a,split,out,depth+1);if(hit||!out.supported)return hit;
            return traverse(world,zone,far,ray,split,b,out,depth+1);
        }
        return traverse(world,zone,n.back,ray,a,b,out,depth+1);
    }
    return traverse(world,zone,n.front,ray,a,b,out,depth+1);
}
inline QueryResult collide(const World& world,Ray& ray){
    QueryResult out{};if(!valid(ray.start)||!valid(ray.end)||!valid(ray.direction)||!std::isfinite(ray.inverse_length)){out.supported=false;return out;}
    out.transition=traverse(world,nullptr,world.node_count?0:0x40000000u,ray,ray.start,ray.end,out);return out;
}
struct Provider {
    const World& world;Ray pending{};bool initialized=false;std::uint32_t scene_queries=0;
    eqoa_movement_fit::Call init(eqoa_movement_commit::EnvRay& q,Vec3 a,Vec3 b,std::uint32_t mask){
        initialized=initialize(pending,a,b,mask);q={a,b,{b.x-a.x,b.y-a.y,b.z-a.z},1,mask};return {initialized,0};
    }
    eqoa_movement_fit::Call query(eqoa_movement_commit::EnvRay& q){
        if(!initialized)return {false,0};
        // VIScene::Collide resets first even when the same ray is queried again.
        pending.first=1;const auto r=collide(world,pending);++scene_queries;
        q.time=pending.time;return {r.supported,r.transition?1:0};
    }
    eqoa_movement_commit::EnvFlags flags(Vec3 p){const auto r=locate(world,p);return {r.supported,r.flags};}
};
}
#endif
