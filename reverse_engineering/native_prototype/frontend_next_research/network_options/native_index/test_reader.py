"""Exercise real scoped read-only Windows files plus retained-handle failures."""
import hashlib,json,os,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=HERE/'tests';out.mkdir(exist_ok=True)
    fixtures=Path(tempfile.mkdtemp(prefix='index_',dir=out))
    data={'empty':b'','types12':b'1,2,internal,display\n2,3,internal,display\n',
        'embedded_nul':b'1,x\0' + b'0,y\n','positive':b'0,1,name,label\n','blank':b'\n',
        'nondigit':b'not-a-number,1,name,label\n','overflow':b'2147483648,x\n','oversize':b'0'*(1024*1024+1)}
    files={}
    for name,content in data.items():
        path=fixtures/name/'BWNETCNF/BWNETCNF';path.parent.mkdir(parents=True);path.write_bytes(content);files[str(path)]=sha(path)
    sources=[HERE/name for name in ('index_count.hpp','index_reader.hpp','index_reader.cpp','native_platform.cpp','reader_test.cpp','test_reader.py')]
    pins={str(p):sha(p) for p in sources};compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    exe=out/'reader_test.exe';command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',
        *[str(HERE/name) for name in ('index_reader.cpp','native_platform.cpp','reader_test.cpp')],'-o',str(exe)]
    build=subprocess.run(command,env=env,text=True,capture_output=True);(out/'build.log').write_text(build.stdout+build.stderr);build.check_returncode()
    run=subprocess.run([str(exe),str(fixtures)],env=env,text=True,capture_output=True,timeout=30)
    (out/'run.log').write_text(run.stdout+run.stderr);run.check_returncode()
    assert all(sha(Path(p))==digest for p,digest in files.items()),'Read-only fixture changed'
    assert all(sha(Path(p))==digest for p,digest in pins.items()),'Inputs changed during test'
    result=json.loads(run.stdout);result.update(source_pins=pins,fixture_pins=files,
        source_format_limit='Actual absent, empty and no-type0 files complete with0; positive entries retain the missing environment-service boundary.',
        original_instruction_parity='Count oracle is a separate test; native OS ownership/error boundaries are not original IOP execution.')
    (out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ('source_pins','fixture_pins')},indent=2))
if __name__=='__main__':main()
