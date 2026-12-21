#pragma once
#include <stdint.h>
#include <pbkit/pbkit.h>
// pbkit sends a cache flush and updates the DMA register for every pb_end.
// Keep adjacent state and triangle writes together when they fit in its
// 128-word block. Preserve command order and close before any other user
// of the push buffer, a fence, or a switch to a reused resource.
#define FIELD_DMA_BYTES (1024u*1024u)
static unsigned command_limit;
static uint32_t *command_start,*command_next;
static inline void field_flush(void){
    if(command_start){
        pb_end(command_next);
        command_start=command_next=NULL;
    }
}
static inline uint32_t *field_begin(unsigned reserve){
    if(command_start&&command_next-command_start+reserve>128)field_flush();
    if(!command_start)command_start=command_next=pb_begin();
    return command_next;
}
static inline int field_last_block(void){
    return command_limit&&command_limit<=128u*4u;
}
static inline void field_end(uint32_t *end){
    unsigned bytes=(unsigned)(end-command_next)*4u;
    command_next=end;
    // Reserve space for setup, overlay, present and the jump itself.
    if(!command_limit)command_limit=FIELD_DMA_BYTES-16384u;
    if(bytes>=command_limit){
        field_flush();
        pb_reset();
        command_limit=0;
    }else command_limit-=bytes;
}
