"""Compile the actual Xbox HUD fade and check its source-over result."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os,subprocess
HERE=Path(__file__).resolve().parent
SOURCE=r'''
#include "fade.hpp"
#include <cassert>
#include <cstdio>
#include <cmath>

int main(){
    unsigned n=0;
    for(unsigned a=0;a<=255;++a)for(unsigned v=0;v<=a;++v){
        unsigned pixel=(a<<24)|((a-v)<<16)|(a<<8)|v;
        assert(attenuate_scene(pixel,0)==0xff000000u);
        assert(attenuate_scene(pixel,256)==pixel);
        unsigned last=255;
        for(unsigned k=0;k<=256;++k){
            unsigned out=attenuate_scene(pixel,k);
            assert((out>>24)<=last);
            last=out>>24;
            for(unsigned shift=0;shift<24;shift+=8){
                unsigned rgb=(out>>shift)&255;
                assert(rgb<=last);
                unsigned src=(pixel>>shift)&255;
                assert(rgb==src*k/256);
                // Fading after composition vs the GPU pass: linear over
                // the whole range, so checking black and white is enough.
                for(unsigned bg=0;bg<=1;bg++){
                    double ref=double(src+(255-a)*bg)*k/256;
                    double actual=rgb+(255-last)*bg;
                    assert(std::fabs(ref-actual)<=1.5);
                }
            }
            ++n;
        }
    }
    std::printf("%u fading HUD samples passed\n",n);
}
'''
if __name__=='__main__':
    gxx=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ,PATH=str(gxx.parent)+';'+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE,prefix='fade-') as tmp:
        f=Path(tmp)/'test.cpp'
        f.write_text(SOURCE)
        exe=Path(tmp)/'fade.exe'
        subprocess.run([gxx,'-std=c++17','-O2','-I',HERE.parent/'src',f,'-o',exe],
                       env=env,check=True,timeout=30)
        subprocess.run([exe],env=env,check=True,timeout=15)
