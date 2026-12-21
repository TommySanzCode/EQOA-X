"""Compile authored views and compare all text/line/word bytes to recovered inputs."""
from pathlib import Path
import bisect,hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=HERE.parents[2]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    out=HERE/'host';out.mkdir(exist_ok=True)
    compiler='C:/msys64/mingw64/bin/g++.exe';env=os.environ.copy();env['PATH']=str(Path(compiler).parent)+';'+env['PATH']
    exe=out/'startup_assets_test.exe'
    command=[compiler,'-std=c++11','-O2','-Wall','-Wextra','-Werror','-static',str(HERE/'test_assets.cpp'),str(BASE/'native/startup_assets.cpp'),'-o',str(exe)]
    build=subprocess.run(command,env=env,capture_output=True,text=True);(out/'build.log').write_text(build.stdout+build.stderr);assert build.returncode==0,build.stderr
    run=subprocess.run([str(exe),str(out)],capture_output=True,text=True);(out/'test.log').write_text(run.stdout+run.stderr);assert run.returncode==0,run.stderr
    result=json.loads(run.stdout);meta=json.loads((HERE/'eula_assets.json').read_text())
    assert (out/'native_text.utf16le').read_bytes()==(HERE/'EULA.display.utf16le').read_bytes()
    assert (out/'native_lines.bin').read_bytes()==(HERE/'eula_lines.bin').read_bytes()
    expected=b''.join(w['text'].encode('ascii')+b'\0'for w in meta['words'])
    assert (out/'native_words.bin').read_bytes()==expected
    # Independent span invariants: all original bytes occur once, CR maps to
    # space, and each non-LF break ends at the last space before overflow.
    font=json.loads((ROOT/'native_prototype/frontend_runtime/assets/packed_assets.json').read_text())['font']
    advance={g['codepoint']:g['advance']for g in font['glyphs']}
    raw=(HERE/'EULA.original.txt').read_bytes();normalized=raw.replace(b'\r',b' ').replace(b'\t',b' ')
    data=(out/'native_text.utf16le').read_bytes().decode('utf-16le')[:-1]
    assert data.encode('ascii')==normalized
    reconstructed=''.join(data[l['offset']:l['offset']+l['length']]for l in meta['lines'])
    assert reconstructed==data
    for line in meta['lines']:
        start=line['offset'];lf=data.find('\n',start);assert lf>=start
        segment=data[start:lf];widths=[0]
        for c in segment:widths.append(widths[-1]+advance[ord(c)])
        first_overflow=bisect.bisect_right(widths,500)
        if first_overflow>=len(segment):expected_end=lf+1
        else:
            last_space=data.rfind(' ',start,start+first_overflow+1);assert last_space>=start
            expected_end=last_space+1
        assert start+line['length']==expected_end,(start,line['length'],expected_end)
    result.update({'exact_utf16_words':len(data)+1,'exact_line_u32_words':len(meta['lines'])*2,'independent_wrap_boundaries':len(meta['lines']),'exact_label_bytes':len(expected),'command':command,
        'pins':{str(p.relative_to(BASE)):sha(p.read_bytes())for p in [HERE/'pack_eula.py',HERE/'test_assets.cpp',HERE/'verify_assets.py',HERE/'eula_assets.json',BASE/'native/startup_assets.hpp',BASE/'native/startup_assets.cpp',exe]},
        'limits':['Authored native data views only; original and Xbox code not executed.']})
    (out/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k]for k in ['status','checks','exact_utf16_words','exact_line_u32_words','exact_label_bytes']}))
if __name__=='__main__':main()
