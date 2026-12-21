// Host run of the RWL1 bridge autopilot: writes the snapshot table the target
// must reproduce and a per-frame walker/camera trace. Host execution only.
#include "walk_bridge.hpp"
#include <cstdio>
#include <cstring>
int main(int argc,char** argv){
    if(argc!=3){std::fprintf(stderr,"usage: host expected.bin trace.bin\n");return 2;}
    if(rwl_initialize()!=0){std::fprintf(stderr,"initialize failed\n");return 3;}
    FILE* trace=std::fopen(argv[2],"wb");if(!trace)return 4;
    const unsigned frames=rwl_autopilot_frames()+1;unsigned failures=0;float minimum[3]={1e30f,1e30f,1e30f},maximum[3]={-1e30f,-1e30f,-1e30f};
    for(unsigned f=0;f<frames;++f){
        RwlFrame out;const RwlPad pad{0,0,0,0,0,0};if(rwl_frame(&pad,0,&out)!=0)return 5;
        if(!out.supported){++failures;if(failures<5)std::fprintf(stderr,"frame %u boundary: %s\n",f,out.boundary?out.boundary:"?");}
        for(unsigned k=0;k<3;++k){minimum[k]=out.walker[k]<minimum[k]?out.walker[k]:minimum[k];maximum[k]=out.walker[k]>maximum[k]?out.walker[k]:maximum[k];}
        float row[12]={float(out.frame),out.walker[0],out.walker[1],out.walker[2],out.walker_heading,out.camera_origin[0],out.camera_origin[1],out.camera_origin[2],out.camera_direction[0],out.camera_direction[1],out.camera_direction[2],float(out.autopilot_step)};
        std::fwrite(row,sizeof row,1,trace);
        if(f%120==0||f==frames-1)std::printf("frame %4u step %u walker %.4f %.4f %.4f heading %.4f camera %.4f %.4f %.4f steps %u/%u %s\n",f,out.autopilot_step,out.walker[0],out.walker[1],out.walker[2],out.walker_heading,out.camera_origin[0],out.camera_origin[1],out.camera_origin[2],out.walk_steps,out.camera_steps,out.supported?"ok":out.boundary);
    }
    std::fclose(trace);
    if(rwl_snapshots_done()!=rwl_snapshot_count()){std::fprintf(stderr,"snapshots incomplete %u\n",rwl_snapshots_done());return 6;}
    FILE* expected=std::fopen(argv[1],"wb");if(!expected)return 7;std::fwrite(rwl_snapshots(),rwl_snapshot_bytes(),rwl_snapshot_count(),expected);std::fclose(expected);
    uint32_t candidates=0,overflows=0;const uint32_t mismatches=rwl_culling_selftest(20000,&candidates,&overflows);
    std::printf("{\"frames\":%u,\"failures\":%u,\"snapshot_bytes\":%u,\"snapshots\":%u,\"walker_min\":[%.4f,%.4f,%.4f],\"walker_max\":[%.4f,%.4f,%.4f],\"culling_sweeps\":20000,\"culling_mismatches\":%u,\"culling_candidates\":%u,\"culling_selftest_overflows\":%u,\"culling_run_overflows\":%u}\n",frames,failures,rwl_snapshot_bytes(),rwl_snapshot_count(),minimum[0],minimum[1],minimum[2],maximum[0],maximum[1],maximum[2],mismatches,candidates,overflows,rwl_culling_overflows());
    return (failures||mismatches)?1:0;
}
