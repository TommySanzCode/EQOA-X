"""Local character preview and renderer controls, with no account or network."""
from pathlib import Path
import argparse,json,re,shutil,subprocess,sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from build import DIST,XISO,build,digest
from boot.stage import substitute as sub
from package import player_files


def prepare(work):
    # No screen transitions or text entry. Only the local draft is editable.
    path=work/'field.cpp'
    f=path.read_text()
    f=sub(f,'    else world_list();\n}\nextern "C" void game_loop',
          '''    else {g.race_index=7;race();root(Page::create);l.cursor=3;}
}
extern "C" void game_loop''')
    f=sub(f,'    if(hit(Y))command(RANDOM_NAME,d.race,d.sex);','')
    f=sub(f,'    }else pregame();','''    }else if(l.page==Page::create){
        if(hit(X))probe_mode=(probe_mode+1)%8;
        else if(hit(Y))probe_skin^=1;
        else if(hit(B))probe_dress^=1;
        else if(l.cursor<14 && !hit(start))creation();
        else if(l.cursor>=14)l.cursor=0;
    }''')
    f=sub(f,'    scene_phase(8);','''    char test[100];
    snprintf(test,sizeof test,"Pass %u    Pose %u    Outfit %u",probe_mode,probe_skin,probe_dress);
    c.box(0,0,338,27,ink);c.text(15,4,test,ivory);
    scene_phase(8);''')
    path.write_text('extern "C" {unsigned probe_mode,probe_skin,probe_dress;}\n'+f)
    path=work/'actors.cpp'
    a=sub(path.read_text(),'c.look.active&&p?changes:nullptr','c.look.active&&p&&!probe_dress?changes:nullptr')
    path.write_text('extern "C" unsigned probe_dress;\n'+a)
    path=work/'video.c'
    v=sub(path.read_text(),'if(call->pose&&call->mesh->skinned){','if(!probe_skin&&call->pose&&call->mesh->skinned){')
    v=sub(v,'    p=pb_push1(p,NV097_SET_DEPTH_TEST_ENABLE,kind!=MEDIA_SKY);',
          '''    p=pb_push1(p,NV097_SET_DEPTH_TEST_ENABLE,kind!=MEDIA_SKY && !(kind==MEDIA_ACTOR && probe_mode==1));
    int cull=(kind==MEDIA_ACTOR && (probe_mode==2||probe_mode==3));
    p=pb_push1(p,NV097_SET_CULL_FACE_ENABLE,cull);
    p=pb_push1(p,NV097_SET_CULL_FACE,NV097_SET_CULL_FACE_V_BACK);
    p=pb_push1(p,NV097_SET_FRONT_FACE,probe_mode==2?NV097_SET_FRONT_FACE_V_CW:NV097_SET_FRONT_FACE_V_CCW);''')
    v=sub(v,'const float z_max=16777215.f;','const float z_max=probe_mode==4?65536.f:16777215.f;')
    path.write_text('extern unsigned probe_mode,probe_skin;\n'+v)
    path=work/'gpu_setup.inc'
    v=sub(path.read_text(),'NV097_SET_CONTROL0_TEXTURE_PERSPECTIVE_ENABLE);',
          '''NV097_SET_CONTROL0_TEXTURE_PERSPECTIVE_ENABLE |
                     (probe_mode==5?NV097_SET_CONTROL0_Z_PERSPECTIVE_ENABLE:0));''')
    v=sub(v,'NV097_SET_DEPTH_FUNC,0x203);',
          'NV097_SET_DEPTH_FUNC,probe_mode==6?0x201:probe_mode==7?0x200:0x203);')
    path.write_text(v)


def make(name):
    if not re.fullmatch('[a-z][a-z0-9-]+',name):raise ValueError('Use a unique test name')
    lab=HERE/'runs/boot-focus'
    folder=lab/name
    iso=lab/(name+'.iso')
    if iso.exists():raise FileExistsError(iso)
    folder.mkdir()
    build(fixture=(folder,prepare))
    with TemporaryDirectory(dir=folder) as tmp:
        root=Path(tmp)
        shutil.copyfile(folder/'default.xbe',root/'default.xbe')
        for file in player_files():
            rel=file.relative_to(DIST/'EQOA')
            if rel.parts[0]!='data' or re.match(r'w[0-5]\.',file.name):continue
            (root/rel).parent.mkdir(exist_ok=True)
            shutil.copyfile(file,root/rel)
        with (folder/'disc.log').open('wb') as log:
            subprocess.run([XISO,'-m','-c',root,iso],stdout=log,stderr=subprocess.STDOUT,check=True)
    record={'start':'portrait','xbe':digest(folder/'default.xbe'),'disc':digest(iso)}
    (folder/'build.json').write_text(json.dumps(record,indent=2)+'\n')
    print('Offline portrait fixture',iso,iso.stat().st_size)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    make(p.parse_args().name)
