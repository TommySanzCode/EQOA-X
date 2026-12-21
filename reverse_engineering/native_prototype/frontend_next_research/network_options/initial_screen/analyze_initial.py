"""Create a new isolated NTGUI project and export only initial/source-reference candidates."""
from pathlib import Path
import hashlib,json,subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    elf=ROOT/'extracted/NTGUI2.ELF'
    assert sha(elf)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    project=HERE/'ghidra_project';project.mkdir(exist_ok=True)
    if (project/'NtguiInitial.gpr').exists():raise SystemExit('Existing isolated project retained; use a no-analysis follow-up export.')
    args=['C:/Program Files/Zulu/zulu-25/bin/java.exe','-Xmx1536M','-XX:ParallelGCThreads=2','-XX:CICompilerCount=2',
          '-Djava.system.class.loader=ghidra.GhidraClassLoader','-Dfile.encoding=UTF8','--enable-native-access=ALL-UNNAMED',
          f'-Dapplication.cachedir={HERE/"cache"}',f'-Dapplication.settingsdir={HERE/"settings"}',
          '-cp',str(ROOT/'vendor/ghidra_12.1.3_PUBLIC/Ghidra/Framework/Utility/lib/Utility.jar'),
          'ghidra.Ghidra','ghidra.app.util.headless.AnalyzeHeadless',str(project),'NtguiInitial',
          '-import',str(elf),'-processor','r5900:LE:32:default','-cspec','default','-scriptPath',str(ROOT/'tools')+';'+str(HERE),
          '-preScript','PrepareFrontiers.java','-postScript','ExportInitial.java',str(HERE/'export_01'),
          '-max-cpu','2','-analysisTimeoutPerFile','180','-log',str(HERE/'ghidra.log'),'-scriptlog',str(HERE/'scripts.log')]
    with (HERE/'headless.log').open('w',encoding='utf8')as f:
        result=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT)
    report=dict(exit_code=result.returncode,command=args,source_sha256=sha(elf),
                inputs={str(p):sha(p)for p in [Path(__file__),HERE/'ExportInitial.java',ROOT/'tools/PrepareFrontiers.java']},
                source_unchanged=sha(elf)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223',
                scope='Isolated static NTGUI import; bounded pseudocode export only, no runtime or network execution.')
    (HERE/'analysis_run.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))
    raise SystemExit(result.returncode)
if __name__=='__main__':main()
