#pragma once
// Composite this premultiplied overlay over an unmodified 3D image, then
// fade both to black. light is the amount to keep, in 1/256 increments.
// Scaling RGB alone would leave the scene visible through the empty HUD.
// Replacing its alpha with 255 would turn those pixels black immediately.
inline unsigned attenuate_scene(unsigned pixel,unsigned light) {
    const unsigned alpha=255-(((255-(pixel>>24))*light+128)>>8);
    return (alpha<<24)|((((pixel&0xff00ff)*light)>>8)&0xff00ff)|
        ((((pixel&0xff00)*light)>>8)&0xff00);
}
