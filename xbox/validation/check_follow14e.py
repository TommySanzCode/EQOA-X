"""Exercise the actual Xbox guide, input and camera fields without a server or graphical device."""
from pathlib import Path
import subprocess, tempfile
from check_walking import HERE, XBOX, TOOLS, ENV

def main():
    src=HERE/'runs/boot-focus/fix14e/records/reviewed'
    source=(src/'walk_bridge.cpp').read_text()
    def span(start,end):
        a=source.index(start)
        return source[a:source.index(end,a)]
    case=source[:source.index('// The early camera harness')]
    case+=span('struct Storage {','};')+'};\n'
    case+='Storage player{}; Storage *storage=&player;\n'
    case+=span('struct Bytes {','void reset_view()')
    case+=span('Bytes live_bytes(','extern "C" unsigned *walker_canvas')
    case+=span('extern "C" unsigned walker_guide','extern "C" int walker_enter')
    case+=r'''
#include <cassert>
int main() {
    RwlPad pad{1};
    auto aim_at=[&](float x,float y,float z,unsigned flags=0) {
        float target[]={x,y,z};
        walker_guide(&pad,WALK_FOLLOW|flags,target);
        p::Intent intent{};
        guide(intent);
        return intent;
    };
    auto &w=player.walk;
    assert(aim_at(0,0,2.99f).forward==0);
    auto at3=aim_at(0,0,3);
    assert(at3.forward==1 && at3.walk_only);
    auto at6=aim_at(0,0,6);
    assert(at6.forward==1 && at6.walk_only);
    auto beyond=aim_at(0,0,6.01f);
    assert(beyond.forward==1 && !beyond.walk_only);
    assert(aim_at(1,0,8).turn==.25f && aim_at(-2,0,8).turn==-1);
    assert(aim_at(.5f,0,8).turn==0 && aim_at(8,0,0).forward==0);
    w.setf(0xbc+0x88,1.57079633f);
    assert(aim_at(8,0,0).forward==1);
    w.setf(0xbc+0x88,0);
    assert(aim_at(0,2,8).pitch==0);
    w.set(0xf8,4);
    assert(aim_at(0,2,8).pitch==-1 && aim_at(0,-1,8).pitch==.25f);
    w.setf(0xc0+0x88,-.245f);
    assert(aim_at(0,2,8).pitch==0);
    player.camera.configuration.mode=3;
    player.camera.committed.angles.x=-3.14159274f;
    w.set(0xf8,8);
    assert(aim_at(0,1,8).pitch==0 && aim_at(0,1.1f,8).pitch==-1);
    assert(aim_at(0,-1.1f,8).pitch==1);
    assert(aim_at(1,0,8).orbit==-.125f && aim_at(1,0,8,WALK_INVERTED).orbit==.125f);
    assert(aim_at(-4,0,8).orbit==1 && aim_at(3,0,0).orbit==0);
    float target[]={0,0,8};
    pad.lx=30000;
    assert(walker_guide(&pad,WALK_FOLLOW|WALK_AUTORUN,target)==WALK_FOLLOW);
    for (int v=-32768;v<=32767;v++) {
        pad.ly=v;
        bool cancel=std::fabs(p::scale_stick(live_bytes(pad).forward))>.7f;
        assert(bool(walker_guide(&pad,WALK_FOLLOW,target)&WALK_FOLLOW)==!cancel);
    }
    assert(walker_guide(&pad,WALK_FOLLOW|WALK_LOCKED,target)&WALK_FOLLOW);
    assert(aim_at(0,0,8,WALK_LOCKED).forward==0);
    assert(walker_guide(&pad,WALK_FOLLOW|WALK_FACE,nullptr)==0);
}
'''
    with tempfile.TemporaryDirectory(dir=HERE/'runs') as tmp:
        test=Path(tmp)/'follow.cpp'
        test.write_text(case,encoding='utf-8')
        binary=test.with_suffix('.exe')
        subprocess.run([TOOLS/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off',
                         '-DNOMINMAX','-DWIN32_LEAN_AND_MEAN','-I',HERE,'-I',src,'-I',XBOX/'input',
                         '-I',XBOX.parent/'reverse_engineering/native_prototype/zone_walk_link',
                         '-I',XBOX.parent/'include',test,'-o',binary],env=ENV,check=True)
        subprocess.run([binary],env=ENV,check=True,timeout=20)
    print('Follow distance, committed heading and pitch, orbit, water, locking, stick range passed')

if __name__=='__main__':main()
