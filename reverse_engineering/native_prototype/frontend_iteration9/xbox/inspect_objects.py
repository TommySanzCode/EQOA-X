"""Pin compiled objects and check their direct external symbol providers; no link."""
import hashlib,json,os,re,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
SDK=PROJECT.parents[1]/'vendor/nxdk'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    build=json.loads((HERE/'object_verification.json').read_text())
    assert build['status']=='compiled'
    assert all(sha(PROJECT/p)==v for p,v in build['source_pins'].items())
    env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    def symbols(path,undefined=False):
        r=subprocess.run(['C:/msys64/mingw64/bin/llvm-nm.exe','-f','posix','--undefined-only' if undefined else '--defined-only',str(path)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
        return {line.split()[0] for line in r.stdout.splitlines() if re.match(r'^\S+\s+[A-Za-z?]\s+',line)}
    definitions={};required=set();objects={}
    for name,record in build['objects'].items():
        path=HERE/f'objects/{name}.obj';assert sha(path)==record['sha256']
        objects[name]=record
        for symbol in symbols(path):definitions.setdefault(symbol,[]).append('object:'+name)
        required.update(symbols(path,True))
    libraries=['lib/libpdclib.lib','lib/libwinapi.lib','lib/libxboxrt.lib','lib/libnxdk.lib','lib/libnxdk_hal.lib','lib/xboxkrnl/libxboxkrnl.lib']
    pins={}
    for name in libraries:
        path=SDK/name;pins[name]=sha(path)
        for symbol in symbols(path):definitions.setdefault(symbol,[]).append('sdk:'+name)
    missing=sorted(required-definitions.keys())
    assert not missing,missing
    assert not any('nothrow' in s or s.startswith(('??2@','??3@')) for s in required)
    report={'status':'passed','objects':objects,'source_pins':build['source_pins'],'direct_external_symbols':len(required),'providers':{s:definitions[s] for s in sorted(required)},'sdk_libraries':pins,'unresolved_direct_symbols':missing,'linked':False,'transitive_archive_link_proven':False,'target_executed':False}
    (HERE/'object_symbol_verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','direct_external_symbols','unresolved_direct_symbols','linked','target_executed')}))
if __name__=='__main__':main()
