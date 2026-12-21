param([string]$Module='extracted/MODULES2/SNDDRV.IRX',[string]$Project='SoundDriver',[string]$Output='decompiled')
$ErrorActionPreference='Stop'
$taskRoot=(Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$taskProjects=Join-Path $PSScriptRoot 'ghidra_project'
if(Test-Path -LiteralPath (Join-Path $taskProjects ($Project+'.gpr'))){throw 'Refusing existing project'}
New-Item -ItemType Directory -Path $taskProjects -Force | Out-Null
$taskJar=Join-Path $taskRoot 'vendor/ghidra_12.1.3_PUBLIC/Ghidra/Framework/Utility/lib/Utility.jar'
$taskArgs=@('-Xmx1024M','-XX:ParallelGCThreads=2','-XX:CICompilerCount=2','-Djava.system.class.loader=ghidra.GhidraClassLoader','-Dfile.encoding=UTF8','--enable-native-access=ALL-UNNAMED',('-Dapplication.cachedir='+(Join-Path $PSScriptRoot 'cache')),('-Dapplication.settingsdir='+(Join-Path $PSScriptRoot 'settings')),'-cp',$taskJar,'ghidra.Ghidra','ghidra.app.util.headless.AnalyzeHeadless',$taskProjects,$Project,'-import',(Join-Path $taskRoot $Module),'-processor','MIPS:LE:32:default','-cspec','default','-scriptPath',((Join-Path $taskRoot 'tools')+';'+$PSScriptRoot),'-preScript','PrepareFrontiers.java','-postScript','ExportSound.java',(Join-Path $PSScriptRoot $Output),'-max-cpu','2','-analysisTimeoutPerFile','240','-log',(Join-Path $PSScriptRoot ($Project+'.log')),'-scriptlog',(Join-Path $PSScriptRoot ($Project+'.scripts.log')))
& 'C:/Program Files/Zulu/zulu-25/bin/java.exe' @taskArgs
if($LASTEXITCODE -ne 0){throw 'Driver static analysis failed'}
