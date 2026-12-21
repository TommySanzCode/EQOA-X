#pragma once
#include "renderer.hpp"
#include <cstring>

namespace frontiers {
// The two logo halves and the opaque agreement panel never change after
// fading in. Cache only those pixels. Scrollbar, text, choices and notices
// keep their original callbacks and input on every frame.
struct PanelCache {
    enum Image { None, Logo, Agreement };
    Image kind;
    unsigned commands;
    alignas(16) std::uint32_t pixels[640*448];

    void store(const eqoa_frontend::Renderer& r,Image next) {
        if(r.missing || r.width!=640 || r.height!=448 || r.stride<640)return;
        for(unsigned row=0;row<448;row++)
            std::memcpy(pixels+row*640,r.pixels+row*r.stride,640*4);
        kind=next;
        commands=r.commands;
    }
    bool restore(eqoa_frontend::Renderer& r,Image which) const {
        if(kind!=which || r.width!=640 || r.height!=448 || r.stride<640)return false;
        for(unsigned row=0;row<448;row++)
            std::memcpy(r.pixels+row*r.stride,pixels+row*640,640*4);
        r.commands+=commands;
        return true;
    }
};
}
