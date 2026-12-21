"""Rebuild a short, repeatable turn at each recorded camera using the client camera builder."""
from boot.stage import substitute as sub


def install(src):
    src=sub(src,'    if(!loaded){\n','''    static unsigned warm=0;
    if(!loaded){
        warm=REFRESH_BLOCK;
''')
    src=sub(src,'    unsigned tick=shot.tick+(run?now-start:0);','''    // One untimed sweep to load newly visible objects. The next four
    // sweeps use equal animation times, turn angles and relight times.
    unsigned step=warm?REFRESH_BLOCK-warm:refresh_probe.done%REFRESH_BLOCK;
    if(!step){actors_clear();g.body={};}
    unsigned tick=shot.tick+33u*step;
    float angle=((int)step-20)*.008f;
    float c=cosf(angle),s=sinf(angle);
    view=shot.camera;
    const auto &dir=shot.camera.camera_direction;
    float direction[]={c*dir[0]+s*dir[2],dir[1],c*dir[2]-s*dir[0]};
    camera_look(&view,shot.camera.camera_origin,direction,0);
    camera_range(&view,shot.world);''')
    src=sub(src,'    lighting=shot.weather;','''    lighting=shot.weather;
    // Deliberately invalidate all previously lit scenery at three points.
    // Use a small, deterministic change without altering visibility.
    lighting.ambient[0]+=.0004f*(step/10);''')
    src=sub(src,'    refresh_open(selected);','    if(!warm)refresh_open(selected);')
    src=sub(src,'    refresh_close();','    if(warm){--warm;return;}\n    refresh_close();')
    return src
