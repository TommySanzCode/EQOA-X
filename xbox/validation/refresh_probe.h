// Diagnostic only. No counters or callbacks in the shipped graphics driver.
// CPU and interrupt records occupy separate arrays, with one writer per array.
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
enum { REFRESH_VIEWS=14,REFRESH_BLOCK=40,REFRESH_TOTAL=REFRESH_VIEWS*4*REFRESH_BLOCK,
       REFRESH_BLANKS=8192 };
typedef struct {
    unsigned camera,frame,policy,request_ms,submit_ms,before,acquired,ending,back,front;
    unsigned vblank_ms,reset_ms,wait_ms,texture_loads,reads,errors;
    unsigned triangles,vertices,models,actors,interventions,requeues,bad_start,bad_scene,bad_end;
} RefreshRow;
typedef struct {unsigned blank,front,expected,writing;} RefreshEvent;
typedef struct {
    unsigned magic,capacity,stride,done,events,on,writing,overflow;
    RefreshRow frames[REFRESH_TOTAL];
    RefreshEvent history[REFRESH_BLANKS];
} RefreshProbe;
extern volatile RefreshProbe refresh_probe;
extern volatile unsigned refresh_method;
void refresh_open(unsigned selected);
void refresh_close(void);
#ifdef __cplusplus
}
#endif
