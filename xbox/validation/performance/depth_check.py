"""Compare omitted terrain and props with retained opaque PS2 triangles on a 640x480 grid."""
from probe import *
def compile_oracle():
    # Use the existing near-plane clip and software raster. Keep ordinary
    # terrain as well as props. A deferred layer is never proof of coverage.
    # depth_capture verifies then counts its geometry with its parent mesh.
    text=(V/'freeport_depth.cpp').read_text()
    text=text.replace('assert(p.kind==1);','assert(p.kind==0||p.kind==1);')
    text=text.replace('assert(frame==500&&','assert(frame>0&&')
    text=text.replace('assert(covered>0&&rejected>delta);','')
    text=text.replace('if(!changes&&bad<8)printf','if(!changes)printf')
    text=text.replace('if(changes)bad++;','if(changes){bad++;printf("change %u %d pixels\\n",frame,changes);}')
    text=text.replace('for(auto &item:prev)draw(item,view+35,!match(item,now));', '''
        bool removed=false;
        for(auto &item:prev)if(!match(item,now)){removed=true;break;}
        if(removed){
            for(auto &item:prev)if(!match(item,now))draw(item,view+35,true);
            for(auto &item:now)draw(item,view+35,false);
        }''')
    text=text.replace('assert(argc==4);','assert(argc==5); const float far_z=std::atof(argv[4]);')
    text=text.replace('if(cut[y][x]>keep[y][x])','if(cut[y][x]>keep[y][x]&&(!far_z||cut[y][x]>1.f/far_z))')
    file=W/'oracle.cpp'
    file.write_text(text)
    subprocess.run([cc/'g++.exe','-O3','-std=c++17','-ffp-contract=off','-I',X/'src','-I',P/'include',
                   file,'-o',W/'oracle.exe'],check=True,env=env)
def routes():
    for i in range(80):
        yield [f'bridge{i}',0,4861.5+2*math.sin(i*.32),64,4760-2.49*i,-1.57+.25*math.sin(.09*i),-.1,0,2]
        yield [f'bank{i}',0,4875+25*math.sin(i*.029),54+.03*i,4710-1.9*i,-1.57+.75*math.sin(.1*i),-.09+.2*math.sin(.15*i),0,2]
    for i in range(80):
        a=i*.207
        for tag,x,y,z in [('wall',4892,55,4610),('gate',4861.5,65,4666),('ramp',4861.5,64,4574),('street',25332,57,15752),('door',25328,60,15675),('kas',25050,74,15900),('halas',13059,56,4289)]:
            yield [f'{tag}{i}',0,x+8*math.sin(a*.65),y,z+10*math.cos(a*.58),a,-.12+.18*math.sin(.15*i),0,2]
def prepare(tag):
    exe=build('depth-'+tag,BASE if tag=='baseline' else X/'src','depth_capture.cpp')
    return exe
def compare(tag,rows,old,new):
    world=rows[0][1]
    assert all(r[1]==world and r[7]==rows[0][7] for r in rows)
    path=W/(tag+'.route')
    path.write_text(''.join(' '.join(map(str,r))+'\n' for r in rows))
    before=W/(tag+'-baseline.bin')
    after=W/(tag+'-current.bin')
    for exe,tr in ((old,before),(new,after)):
        subprocess.run([exe,path,tr],env=env,cwd=B,check=True)
    result=subprocess.run([W/'oracle.exe',before,after,B/f'data/w{world}.geo',str(rows[0][7])],capture_output=True,env=env,text=True)
    (W/(tag+'-depth.txt')).write_text(result.stdout+result.stderr)
    print(tag,*(result.stdout.splitlines()[-1:]+result.stderr.splitlines()[-2:]),flush=True)
    if result.returncode:
        issues=[s for s in result.stdout.splitlines() if s.startswith('change')]
        print('first differences',[(rows[int(s.split()[1])][0],s.split()[2]) for s in issues[:8]],flush=True)
    return result.returncode
if __name__=='__main__':
    compile_oracle()
    old=prepare('baseline')
    new=prepare('active')
    sys.exit(compare('approach',list(routes()),old,new))
