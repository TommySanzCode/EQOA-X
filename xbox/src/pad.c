#include <SDL.h>
#include <windows.h>
#include <string.h>
#include "port.h"
static SDL_GameController *gamepad;
static volatile LONG polling;
// Connection timing only. Never publish player input or text in this record.
volatile unsigned frontiers_input[6]={0x31444150};
void pad_vibrate(unsigned power,unsigned duration,unsigned mode){
    if(InterlockedCompareExchange(&polling,0,0)||!gamepad)return;
    unsigned low=(mode>255?255:mode)*257u;
    unsigned high=(power==1?255:power&255)*257u;
    SDL_GameControllerRumble(gamepad,low,high,duration);
}
static void poll_pad(RwlPad *pad)
{
    SDL_Event event;
    memset(pad,0,sizeof *pad);
    while (SDL_PollEvent(&event)) {
        if (event.type==SDL_CONTROLLERDEVICEADDED && !gamepad) gamepad=SDL_GameControllerOpen(event.cdevice.which);
        else if (event.type==SDL_CONTROLLERDEVICEREMOVED && gamepad && gamepad==SDL_GameControllerFromInstanceID(event.cdevice.which)) {SDL_GameControllerClose(gamepad);gamepad=NULL;}
    }
    if (!gamepad) return;
    SDL_GameControllerUpdate();
    pad->valid=1;
    pad->lx=SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_LEFTX);pad->ly=SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_LEFTY);
    pad->rx=SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_RIGHTX);pad->ry=SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_RIGHTY);
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_A)) pad->buttons|=RWL_BUTTON_A;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_B)) pad->buttons|=RWL_BUTTON_B;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_X)) pad->buttons|=RWL_BUTTON_X;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_Y)) pad->buttons|=RWL_BUTTON_Y;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_START)) pad->buttons|=RWL_BUTTON_START;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_BACK)) pad->buttons|=RWL_BUTTON_BACK;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_DPAD_UP)) pad->buttons|=PAD_UP;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_DPAD_DOWN)) pad->buttons|=PAD_DOWN;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_DPAD_LEFT)) pad->buttons|=PAD_LEFT;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_DPAD_RIGHT)) pad->buttons|=PAD_RIGHT;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_LEFTSHOULDER)) pad->buttons|=PAD_WHITE;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_RIGHTSHOULDER)) pad->buttons|=PAD_BLACK;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_LEFTSTICK)) pad->buttons|=PAD_L3;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_RIGHTSTICK)) pad->buttons|=PAD_R3;
    if (SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_TRIGGERLEFT)>12000) pad->buttons|=PAD_LT;
    if (SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_TRIGGERRIGHT)>12000) pad->buttons|=PAD_RT;
}

// USB hub reset and first device enumeration can take several vblanks.
// Only one thread owns the SDL input queue at any time. Return it to the
// normal render loop after the first report. Held keys must still be
// released before the first menu action (see field.cpp).
static DWORD WINAPI acquire_pad(void *unused) {
    RwlPad first;
    const DWORD started=GetTickCount();
    do {
        poll_pad(&first);
        if(first.valid)break;
        Sleep(4);
    }while(GetTickCount()-started<3500);
    frontiers_input[4]=GetTickCount()-started;
    InterlockedExchange(&polling,0);
    return 0;
}
void pad_start(void) {
    if(InterlockedCompareExchange(&polling,1,0)!=0)return;
    HANDLE worker=CreateThread(NULL,65536,acquire_pad,NULL,0,NULL);
    if(worker)CloseHandle(worker);else InterlockedExchange(&polling,0);
}
void read_pad(RwlPad *pad) {
    if(InterlockedCompareExchange(&polling,0,0)){
        memset(pad,0,sizeof *pad);
        ++frontiers_input[5];
        return;
    }
    poll_pad(pad);
    if(pad->valid&&!frontiers_input[1])++frontiers_input[2];
    if(!pad->valid&&frontiers_input[1]){
        ++frontiers_input[3];
        pad_start();
    }
    frontiers_input[1]=pad->valid;
}

