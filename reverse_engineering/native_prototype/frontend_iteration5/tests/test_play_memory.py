from pathlib import Path
import hashlib,json,os,subprocess,struct
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
FRT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=HERE/'play_memory_host';out.mkdir(exist_ok=True)
    rel_path=ROOT/'module_research/recovered_AUT/MCERR.REL';rel=rel_path.read_bytes()
    proof_path=FRT/'storage_source/mcerr_source_evidence.json';proof=json.loads(proof_path.read_text())
    assert hashlib.sha256(rel).hexdigest()==proof['input_sha256']['MCERR.REL']
    selected={0xa03020,0xa002b0,0xa002c0,0xa00350,0xa004c0,0xa006d0,0xa00868,0xa00c98,0xa00f18,0xa02e18}
    functions=[]
    for r in proof['functions']:
        va=int(r['va'],16)
        if va not in selected:continue
        b=rel[int(r['offset'],16):int(r['offset'],16)+r['bytes']]
        assert hashlib.sha256(b).hexdigest()==r['original_sha256']
        assert b==(FRT/'storage_source'/f'{va:08x}.original_mips.bin').read_bytes()
        functions.append(r)
    assert len(functions)==len(selected)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    r=subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'play_memory_test.cpp'),'-o',str(out/'test.exe')],env=env,capture_output=True,text=True);(out/'build.log').write_text(r.stdout+r.stderr)
    if r.returncode:raise SystemExit(r.stderr)
    r=subprocess.run([str(out/'test.exe')],env=env,capture_output=True,text=True,check=True);report=json.loads(r.stdout)
    report.update(source_functions=functions,source_words=sum(x['bytes']//4 for x in functions),inputs={str(p):sha(p)for p in [rel_path,proof_path,FRT/'native/play_memory.hpp',HERE/'play_memory_test.cpp',Path(__file__)]})
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout)
if __name__=='__main__':main()
