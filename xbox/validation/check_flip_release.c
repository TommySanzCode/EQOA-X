// Compile the local VBL guard on the desktop. One-to-one, permuted and
// repeated drawing slots must behave identically. No device is required.
#include <stdint.h>
#include <stdio.h>
#include <assert.h>

static unsigned front,reads;
static int pb_running,pb_debug_screen_active;
static unsigned pb_BackBufferIndex[3];
static const unsigned pb_FBAddr[3]={0x81004000,0x81208000,0x8140c000};
#define VIDEOREG(register_name) (reads++,front)
#include "flip_release.inc"

int main(void){
    unsigned count=0;
    for(unsigned layout=0;layout<27;layout++){
        unsigned n=layout;
        for(int i=0;i<3;i++,n/=3)pb_BackBufferIndex[i]=n%3;
        for(unsigned mask=0;mask<256;mask++){
            for(unsigned flags=0;flags<4;flags++){
                unsigned seen=0;
                int next=0;
                pb_running=flags&1;
                pb_debug_screen_active=flags&2;
                for(int j=0;j<8;j++){
                    unsigned supposed=pb_BackBufferIndex[next];
                    unsigned displayed=(mask>>j&1)?supposed:(supposed+1)%3;
                    front=(pb_FBAddr[displayed]&0x03ffffffu)|0xc0000000u;
                    unsigned was=front;
                    reads=0;
                    int release=allow_display_release(next);
                    assert(release==(!pb_running||pb_debug_screen_active||seen||displayed==supposed));
                    assert(reads<=1&&front==was);
                    if(release){seen=0;next=(next+1)%3;}
                    else{assert(seen==0);seen=1;}
                    count++;
                }
                front=pb_FBAddr[pb_BackBufferIndex[next]];
                assert(allow_display_release(next));
            }
        }
    }
    printf("%u release decisions, all matched\n",count);
    return 0;
}
