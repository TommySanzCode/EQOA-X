#include "geometry.hpp"
#include <iostream>
int main(){uint32_t texture,palette;uint16_t width,psm,tw,th;while(std::cin>>texture>>palette>>width>>psm>>tw>>th)std::cout<<eqoa::network_font::Material::tex1<<' '<<eqoa::network_font::Material::tex0(texture,palette,width,psm,tw,th)<<'\n';}
