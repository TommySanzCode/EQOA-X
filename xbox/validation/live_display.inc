// Private console only. Called from the existing display handler when
// its queue is nonempty. With an empty queue the front cannot change.
static volatile struct {
    unsigned last_front,last_change,changes,over2,over3,ready,deferred,missed;
} display_tally;
volatile unsigned drawing_address,slot_guards,slot_retries,slot_conflict,scan_conflict;
static unsigned animation_reuses,animation_bytes;
void note_animation_reuse(unsigned bytes){
    animation_reuses++;
    animation_bytes+=bytes;
}
static void display_ready(unsigned front){
    const unsigned epoch=pb_vbl_counter;
    display_tally.ready++;
    if(front==drawing_address&&front)scan_conflict++;
    if(front==display_tally.last_front)return;
    unsigned held=epoch-display_tally.last_change;
    if(held>2)display_tally.over2+=held-2;
    if(held>3)display_tally.over3+=held-3;
    display_tally.last_front=front;
    display_tally.last_change=epoch;
    display_tally.changes++;
}
void display_totals(volatile unsigned *out){
    // Single CPU. Re-read the sequence after a possible interrupt.
    volatile DWORD *clock=&pb_vbl_counter;
    unsigned epoch;
    do {
        epoch=*clock;
        unsigned age=epoch-display_tally.last_change+1;
        out[0]=epoch;
        out[1]=display_tally.changes;
        out[2]=display_tally.over2+(age>2?age-2:0);
        out[3]=display_tally.over3+(age>3?age-3:0);
        out[4]=display_tally.ready;
        out[5]=display_tally.deferred;
        out[6]=display_tally.missed;
        out[7]=slot_guards;
        out[8]=slot_retries;
        out[9]=slot_conflict;
        out[10]=scan_conflict;
    } while(epoch!=*clock);
    out[11]=animation_reuses;
    out[12]=animation_bytes;
    animation_reuses=animation_bytes=0;
}
