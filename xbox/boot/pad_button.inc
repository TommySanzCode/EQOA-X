void Renderer::xbox_button(char c,int x,int y,float opacity){
    render_profile::Scope measured(render_profile::Part::Button);
    ++commands;
    if(c!='A' && c!='B'){++missing;return;}
    if(!(opacity>0))return;
    const unsigned* sprite=pad_icon(c=='A'?PAD_ICON_A:PAD_ICON_B);
    // Preserve the original footer's 18px advance and centre. The old 15px
    // button started at x+1,y+1. New 17px art grows one pixel on each side.
    static_assert(PAD_ICON_SIZE==17);
    const auto tint=gs_math::vertex_rgba({1,1,1,opacity},{255,255,255,255},3);
    for(int row=0;row<PAD_ICON_SIZE;++row){
        const int py=y+row;
        if(py<0||py>=int(height))continue;
        for(int col=0;col<PAD_ICON_SIZE;++col){
            const int px=x+col;
            if(px<0||px>=int(width))continue;
            const unsigned pixel=sprite[row*PAD_ICON_SIZE+col];
            const gs_math::Rgba8 texel={std::uint8_t(pixel>>16),std::uint8_t(pixel>>8),
                                        std::uint8_t(pixel),std::uint8_t(pixel>>24)};
            const auto src=renderer_fast::modulate(texel,tint);
            if(!src.a)continue; // transparent texels must not dither the panel
            renderer_fast::shade<true>(pixels[py*stride+px],src,renderer_fast::dither(px,py,true));
        }
    }
}
