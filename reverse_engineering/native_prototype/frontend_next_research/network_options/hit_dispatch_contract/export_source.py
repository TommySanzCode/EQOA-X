"""Own-directory, bounded read-only original hit-dispatch source export."""
from pathlib import Path
import argparse,hashlib,json,subprocess
HERE=Path(__file__).resolve().parent;INITIAL=HERE.parent/'initial_screen';ROOT=HERE.parents[3]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('addresses',nargs='?');p.add_argument('--refs',action='store_true');a=p.parse_args()
    if not a.name.replace('_','').isalnum():raise ValueError('Safe output name required')
    output=HERE/a.name
    if output.exists():raise FileExistsError(output)
    original=ROOT/'extracted/NTGUI2.ELF'
    if sha(original)!='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223':raise ValueError('Original changed')
    initial=json.loads((INITIAL/'analysis_run.json').read_text())['command'];cmd=initial[:initial.index('-import')]
    cmd=[f'-Dapplication.cachedir={HERE/"cache"}'if v.startswith('-Dapplication.cachedir=')else f'-Dapplication.settingsdir={HERE/"settings"}'if v.startswith('-Dapplication.settingsdir=')else v for v in cmd]
    if a.refs:
        script=HERE/'ExportCursorReferences.java'
        source=(INITIAL/'ExportReferences.java').read_text().replace('class ExportReferences','class ExportCursorReferences').replace('0x50294cL,0x1b6000L,0x4c6bd0L,0x4c6cd8L','0x1b8d30L,0x1b8d34L,0x14f0d4L,0x14f668L')
        if script.exists() and script.read_text()!=source:raise ValueError('Script changed')
        script.write_text(source)
    else:script=INITIAL/'ExportSelected.java'
    cmd += ['-process','NTGUI2.ELF','-readOnly','-noanalysis','-scriptPath',str(script.parent),'-postScript',script.name,str(output)]
    if not a.refs:cmd += [a.addresses,'calls']
    cmd += ['-max-cpu','2','-log',str(HERE/(a.name+'.log')),'-scriptlog',str(HERE/(a.name+'.scripts.log'))]
    with (HERE/(a.name+'.headless.log')).open('x')as stream:r=subprocess.run(cmd,stdout=stream,stderr=subprocess.STDOUT,timeout=180)
    report=dict(exit_code=r.returncode,command=cmd,original_sha256=sha(original),script_sha256=sha(script))
    report['exported']=all((output/name).is_file() for name in ('instructions.tsv','functions.tsv','decompiled.c'))
    (HERE/(a.name+'.run.json')).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report));r.check_returncode()
    if not report['exported']:raise ValueError('Headless script did not produce the required source files')
if __name__=='__main__':main()
