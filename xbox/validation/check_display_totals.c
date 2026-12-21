// Test the private recorder's display counter using every binary display
// history through 16 blanks. No snapshots are loaded from a running guest.
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef unsigned DWORD;
static DWORD pb_vbl_counter;
#include "live_display.inc"

int main(void){
    unsigned cases=0;
    for(unsigned mask=0;mask<65536;mask++){
        memset((void*)&display_tally,0,sizeof display_tally);
        unsigned front=0,changes=0,age=1,over=0,extra=0,attempts=0;
        for(unsigned i=0;i<16;i++){
            pb_vbl_counter=i+1;
            if(mask>>i&1){
                front=front%3+1;
                display_ready(front);
                changes++;attempts++;age=1;
            }else{
                if(i%3==1){display_ready(front);attempts++;}
                age++;
            }
            if(age>2)over++;
            if(age>3)extra++;
            note_animation_reuse(7000+i);
            note_animation_reuse(10000);
            unsigned row[13];
            display_totals(row);
            assert(row[0]==i+1&&row[1]==changes&&row[2]==over&&row[3]==extra&&row[4]==attempts);
            assert(row[9]==0&&row[10]==0&&row[11]==2&&row[12]==17000+i);
            display_totals(row);
            assert(row[11]==0&&row[12]==0);
            cases++;
        }
    }
    unsigned row[13];
    drawing_address=0x01000000;
    ++pb_vbl_counter;display_ready(drawing_address);display_totals(row);
    assert(row[10]==1);
    printf("%u display samples, actor reuse reset and collision flag passed\n",cases);
}
