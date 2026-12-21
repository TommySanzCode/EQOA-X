#pragma once
#include "../environment_scene/environment.hpp"
#include "../sphere_query/sphere.hpp"
#include "media.h"
namespace region {
extern eqoa_environment::World world;
std::size_t select(float sx,float sy,float sz,float ex,float ey,float ez,float radius,
                   eqoa_sphere::Triangle *out,std::size_t capacity,bool camera);
}
bool open_zone_assets(unsigned world);
