$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$taskJava = 'C:/Program Files/Zulu/zulu-25/bin/java.exe'
$taskJar = Join-Path $taskRoot 'vendor/ghidra_12.1.3_PUBLIC/Ghidra/Framework/Utility/lib/Utility.jar'
$taskScripts = (Join-Path $taskRoot 'tools') + ';' + $PSScriptRoot
$taskArgs = @('-Xmx1536M', '-XX:ParallelGCThreads=2', '-XX:CICompilerCount=2', '-Djava.system.class.loader=ghidra.GhidraClassLoader', '-Dfile.encoding=UTF8', '--enable-native-access=ALL-UNNAMED', ('-Dapplication.cachedir=' + (Join-Path $PSScriptRoot 'cache')), ('-Dapplication.settingsdir=' + (Join-Path $PSScriptRoot 'settings')), '-cp', $taskJar, 'ghidra.Ghidra', 'ghidra.app.util.headless.AnalyzeHeadless', (Join-Path $PSScriptRoot 'ghidra_project'), 'SetupFrontend', '-process', 'SETUP.analysis.elf', '-noanalysis', '-scriptPath', $taskScripts, '-postScript', 'RecoverSetupCallbacks.java', (Join-Path $PSScriptRoot 'decompiled_callbacks'), '-max-cpu', '2', '-log', (Join-Path $PSScriptRoot 'callbacks.log'), '-scriptlog', (Join-Path $PSScriptRoot 'callbacks_scripts.log'))
& $taskJava @taskArgs
if ($LASTEXITCODE -ne 0) { throw 'SETUP callback analysis failed; inspect new local logs.' }
