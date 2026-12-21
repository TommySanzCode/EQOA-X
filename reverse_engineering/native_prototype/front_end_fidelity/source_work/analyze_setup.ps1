$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$taskProjects = Join-Path $PSScriptRoot 'ghidra_project'
$taskOutput = Join-Path $PSScriptRoot 'decompiled'
if (Test-Path -LiteralPath (Join-Path $taskProjects 'SetupFrontend.gpr')) { throw 'New project already exists; do not overwrite it.' }
New-Item -ItemType Directory -Path $taskProjects -Force | Out-Null
$taskJava = 'C:/Program Files/Zulu/zulu-25/bin/java.exe'
$taskJar = Join-Path $taskRoot 'vendor/ghidra_12.1.3_PUBLIC/Ghidra/Framework/Utility/lib/Utility.jar'
$taskScripts = (Join-Path $taskRoot 'tools') + ';' + $PSScriptRoot
$taskArgs = @('-Xmx1536M', '-XX:ParallelGCThreads=2', '-XX:CICompilerCount=2', '-Djava.system.class.loader=ghidra.GhidraClassLoader', '-Dfile.encoding=UTF8', '--enable-native-access=ALL-UNNAMED', ('-Dapplication.cachedir=' + (Join-Path $PSScriptRoot 'cache')), ('-Dapplication.settingsdir=' + (Join-Path $PSScriptRoot 'settings')), '-cp', $taskJar, 'ghidra.Ghidra', 'ghidra.app.util.headless.AnalyzeHeadless', $taskProjects, 'SetupFrontend', '-import', (Join-Path $PSScriptRoot 'SETUP.analysis.elf'), '-processor', 'r5900:LE:32:default', '-cspec', 'default', '-scriptPath', $taskScripts, '-preScript', 'PrepareFrontiers.java', '-postScript', 'ExportSetup.java', $taskOutput, '-max-cpu', '2', '-analysisTimeoutPerFile', '240', '-log', (Join-Path $PSScriptRoot 'ghidra.log'), '-scriptlog', (Join-Path $PSScriptRoot 'scripts.log'))
& $taskJava @taskArgs
if ($LASTEXITCODE -ne 0) { throw 'SETUP static analysis failed; inspect new local logs.' }
