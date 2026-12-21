// Include directly above nxdk's pb_vbl_handler in the local build.
// The interrupt selects the scanout. The deferred handler can see a
// newly ready frame even if the interrupt never selected its address.
// Keep that slot for one more blank. A second miss releases it through
// the original path, including the existing drawing-surface safeguard.
// Never poll for a future blank or update the display from this callback.
static int allow_display_release(int next)
{
    static unsigned retry;
    if (pb_running && !pb_debug_screen_active && !retry &&
        (VIDEOREG(PCRTC_START)&0x03ffffffu) !=
        (pb_FBAddr[pb_BackBufferIndex[next]]&0x03ffffffu)) {
        retry=1;
        return 0;
    }
    retry=0;
    return 1;
}
