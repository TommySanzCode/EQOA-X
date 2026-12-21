"""Compare ordinary movement and camera state on the frozen Xbox sources."""
import shutil,hashlib,json,struct,tempfile
from pathlib import Path
from check_walking import HERE,XBOX,build,run,sha

def main():
    runs=HERE/'runs'
    routes=runs/'local-kkpz_dwr/routes47/routes.json'
    views=json.loads(routes.read_text())
    assert len(views)==12 and set(v['world'] for v in views)==set(range(6))
    data=XBOX/'dist/playtests/Build-05/EQOA/data'
    report={'source':{},'routes':sha(routes),'frames':8640,'worlds':6,'trials':36}
    with tempfile.TemporaryDirectory(dir=runs) as tmp:
        root=Path(tmp)
        path=root/'input.bin'
        path.write_bytes(b''.join(struct.pack('<II3f',v['world'],v['zone'],*v['feet']) for v in views))
        previous=None
        for rev in ('14f','14g'):
            src=runs/'boot-focus'/('fix'+rev)/'records/reviewed'
            exe=root/(rev+'.exe')
            report['source'][rev]={n:sha(src/n) for n in ('walk_bridge.cpp','region.cpp','media.cpp','sky.cpp')}
            if rev=='14f':
                src=shutil.copytree(src,root/'oracle')
                bridge=src/'walk_bridge.cpp'
                body=bridge.read_text()
                old='if(!session||!out)return 1;'
                assert body.count(old)==1
                # Independent wide-integer oracle for VITimer (491.52 interrupts/sec).
                body=body.replace(old,old+' now_ms=uint32_t((uint64_t(now_ms)*49152u/100000u)*2u);')
                bridge.write_text(body)
                report['oracle']='14f replay after floor(ms * 49152 / 100000) * 2'
            build(src,exe)
            state,width,_,active=run(exe,path,data,root/'replay.bin')
            if previous is not None and state!=previous:
                i=next((i for i,(a,b) in enumerate(zip(previous,state)) if a!=b),min(len(previous),len(state)))
                raise ValueError(f'First difference at frame {i//width} offset {i%width}')
            previous=state
            report.update(active=active,width=width,digest=hashlib.sha256(state).hexdigest())
            print(rev,active,'active trials',width,report['digest'],flush=True)
    dest=HERE/'reference14g/movement.json'
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    main()
