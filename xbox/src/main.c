// Xbox game entry. The title frontend supplies options via the XBE launch page.
#include <windows.h>
#include <hal/xbox.h>
#include <hal/debug.h>
#include <xboxkrnl/xboxkrnl.h>
#include <SDL.h>
#include <string.h>
#include "port.h"
#include "media.h"
#include "sound.h"
#include "frame_counts.h"
FrameCounts frame_counts;
unsigned scene_time_ms(void){return GetTickCount();}
int reserve_media(void);
volatile unsigned frontiers_stage[26]={0x58424546,0};
unsigned scene_stats[17];
volatile unsigned frontiers_cost[9];
static unsigned previous_ms;
void scene_phase(unsigned index){
    unsigned now=GetTickCount();
    scene_stats[index]=now-previous_ms;
    previous_ms=now;
}
#if defined(FRONTIERS_BOOT_TRACE)
extern void WinMainCRTStartup(void);
void __attribute__((no_stack_protector)) frontiers_entry(void){
    boot_step(91);WinMainCRTStartup();frontiers_stage[6]=1;
}
static void pre(void){boot_step(92);}
static int early(void){boot_step(93);return 0;}
static void constructors(void){boot_step(94);}
__attribute__((section(".CRT$XXB"))) void (*frontiers_pre)(void)=pre;
__attribute__((section(".CRT$XIB"))) int (*frontiers_early)(void)=early;
__attribute__((section(".CRT$XCB"))) void (*frontiers_ctors)(void)=constructors;
#endif
int main(void){
    boot_step(1);
    unsigned long type=0;
    const unsigned char *payload=NULL;
    FrontLaunch options={0};
    if(!XGetLaunchInfo(&type,&payload)&&type==LDT_TITLE&&payload){
        memcpy(&options,payload,sizeof options);
        if(options.magic==FRONT_COOKIE)sound_pending(payload+sizeof options);
    }
    if(options.magic!=FRONT_COOKIE){
        memset(&options,0,sizeof options);
        options.action=FRONT_SETUP;
        options.fx_volume=options.music_volume=1.0f;
        options.third_person=options.battle_music=options.sound_output=1;
    }
    boot_step(2);
    // Title PCM is ready in the launch page. Resume it while Xbox USB
    // settles instead of keeping both channels silent until the first pad.
    int controller=SDL_Init(SDL_INIT_TIMER);
    if(!reserve_media()){
        boot_step(98);
        debugPrint("Cannot reserve Xbox world memory.\n");Sleep(4000);media_return_title();return 1;
    }
    boot_step(13);
    sound_start(&options);
    boot_step(14);
    if(!controller)controller=SDL_InitSubSystem(SDL_INIT_GAMECONTROLLER);
    if(!controller)pad_start();
    boot_step(3);
    if(controller!=0||!video_open()){
        frontiers_stage[2]=frontiers_stage[1];
        boot_step(99);
        debugPrint("Frontiers could not start the Xbox video or controller system.\n");
        Sleep(4000);
        media_return_title();return 1;
    }
    boot_step(10);
    int loaded=media_init();
    frontiers_stage[3]=loaded;
    boot_step(11);
    game_init(&options,loaded);
    boot_step(12);
    for(;;){
        RwlPad pad;
        read_pad(&pad);
        frontiers_stage[4]++;
        memset(scene_stats,0,sizeof scene_stats);
        frame_counts=(FrameCounts){0};
        previous_ms=GetTickCount();
        game_loop(pad,previous_ms);
        frontiers_cost[1]=frame_counts.reads;
        frontiers_cost[2]=frame_counts.read_bytes;
        frontiers_cost[3]=frame_counts.read_ms;
        frontiers_cost[4]=frame_counts.gpu_wait_ms;
        frontiers_cost[5]=frame_counts.errors;
        frontiers_cost[6]=video_memory_kib();
        if(frontiers_stage[4]==1||!(frontiers_stage[4]%30))frontiers_cost[7]=free_kib();
        frontiers_cost[8]=frontiers_stage[4];
        frontiers_cost[0]=0x31545343;
        frontiers_stage[8]=0x32534650;
        for(unsigned i=0;i<17;i++)frontiers_stage[i+9]=scene_stats[i];
        frontiers_stage[5]++;
    }
}
