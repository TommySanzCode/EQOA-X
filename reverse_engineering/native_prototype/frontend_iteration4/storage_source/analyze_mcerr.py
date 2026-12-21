"""Independent static MCERR export; never writes an existing Ghidra project."""
from pathlib import Path
import subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def main():
    old=ROOT/'native_prototype/front_end_fidelity/source_work'
    src=(old/'ExportSetup.java').read_text().replace('ExportSetup','ExportMcerr').replace('0x400100','0xa00100').replace('0x417000','0xa10000').replace('SETUP','MCERR').replace('0x17000','0x10000')
    (HERE/'ExportMcerr.java').write_text(src)
    project=HERE/'ghidra_project';project.mkdir(exist_ok=True)
    if (project/'McerrRuntime.gpr').exists():raise SystemExit('Project exists; refusing overwrite')
    args=['C:/Program Files/Zulu/zulu-25/bin/java.exe','-Xmx1536M','-XX:ParallelGCThreads=2','-XX:CICompilerCount=2','-Djava.system.class.loader=ghidra.GhidraClassLoader','-Dfile.encoding=UTF8','--enable-native-access=ALL-UNNAMED',f'-Dapplication.cachedir={HERE/"cache"}',f'-Dapplication.settingsdir={HERE/"settings"}','-cp',str(ROOT/'vendor/ghidra_12.1.3_PUBLIC/Ghidra/Framework/Utility/lib/Utility.jar'),'ghidra.Ghidra','ghidra.app.util.headless.AnalyzeHeadless',str(project),'McerrRuntime','-import',str(old/'SETUP.analysis.elf'),'-processor','r5900:LE:32:default','-cspec','default','-scriptPath',str(ROOT/'tools')+';'+str(HERE),'-preScript','PrepareFrontiers.java','-postScript','ExportMcerr.java',str(HERE/'mcerr_decompiled'),'-max-cpu','2','-analysisTimeoutPerFile','240','-log',str(HERE/'ghidra.log'),'-scriptlog',str(HERE/'scripts.log')]
    with (HERE/'headless.log').open('w',encoding='utf-8') as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT)
    if r.returncode:raise SystemExit(f'Analysis failed {r.returncode}; see headless.log')
    print((HERE/'mcerr_decompiled/summary.txt').read_text())
if __name__=='__main__':main()
