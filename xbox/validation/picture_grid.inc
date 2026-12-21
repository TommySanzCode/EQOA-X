// Component fixture only. Capture source RGB submitted for each visible
// frame without touching the write-combined scanout surface. The regular
// scanout observations check the subsequent copy, border and actual swap.
extern "C" {
volatile unsigned char frontiers_picture_grid[2885][4+32*14*3]={};
}
static void sample_movie(const std::uint32_t* pixels,unsigned stride){
    unsigned n=frontiers_buffers[0];
    if(n<9 || n>2893)return;
    auto dst=frontiers_picture_grid[n-9];
    unsigned i=4;
    for(unsigned y=(n*13)%32;y<448;y+=32){
        for(unsigned x=(n*7)%20;x<640;x+=20){
            auto pixel=pixels[y*stride+x];
            dst[i++]=(pixel>>16)&255;
            dst[i++]=(pixel>>8)&255;
            dst[i++]=pixel&255;
        }
    }
    dst[0]='P';dst[1]='X';dst[2]=n&255;dst[3]=n>>8;
}
