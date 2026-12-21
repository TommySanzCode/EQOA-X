param(
    [string]$IsoPath,
    [string]$ProjectName = 'Frontiers_Reproduced',
    [string]$JavaHome = 'C:\Program Files\Android\Android Studio\jbr',
    [switch]$DecodeDnas
)
$ErrorActionPreference = 'Stop'
$taskWorkspace = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if (-not $IsoPath) { $IsoPath = Join-Path $taskWorkspace 'EverQuest - Online Adventures - Frontiers.iso' }
$taskAnalysis = Join-Path $taskWorkspace 'reverse_engineering'
$taskHeadless = Join-Path $taskAnalysis 'vendor\ghidra_12.1.3_PUBLIC\support\analyzeHeadless.bat'
$taskProjects = Join-Path $taskAnalysis 'ghidra_projects'
if ($ProjectName -notmatch '^[A-Za-z0-9_-]+$') { throw 'ProjectName must contain only letters, digits, underscores and hyphens.' }
if (Test-Path -LiteralPath (Join-Path $taskProjects ($ProjectName + '.gpr'))) { throw 'That Ghidra project already exists. Supply a new ProjectName to preserve it.' }
if (-not (Test-Path -LiteralPath $taskHeadless)) { throw 'Portable Ghidra is missing. See vendor/toolchain_provenance.json.' }
if (-not (Test-Path -LiteralPath (Join-Path $JavaHome 'bin\java.exe'))) { throw 'JavaHome must point to an installed JDK 21.' }
$taskOldJavaHome = $env:JAVA_HOME
$taskOldPath = $env:PATH
Push-Location $taskWorkspace
try {
    $env:JAVA_HOME = $JavaHome
    $env:PATH = (Join-Path $JavaHome 'bin') + ';' + $env:PATH
    & python reverse_engineering/tools/inspect_iso.py $IsoPath reverse_engineering
    if ($LASTEXITCODE -ne 0) { throw 'ISO inventory failed.' }
    & python reverse_engineering/tools/inspect_elf.py reverse_engineering/extracted/SLUS_207.44 reverse_engineering/elf
    if ($LASTEXITCODE -ne 0) { throw 'ELF inspection failed.' }
    & python reverse_engineering/module_research/inspect_snr.py reverse_engineering/extracted/SLUS_207.44
    if ($LASTEXITCODE -ne 0) { throw 'Boot symbol inspection failed.' }
    & python reverse_engineering/module_research/inspect_snr.py reverse_engineering/extracted/UTIL.REL
    if ($LASTEXITCODE -ne 0) { throw 'Utility symbol inspection failed.' }
    & python reverse_engineering/module_research/build_analysis_elf.py
    if ($LASTEXITCODE -ne 0) { throw 'Analysis image reconstruction failed.' }
    $taskInputImage = 'reverse_engineering/module_research/boot_util_analysis.elf'
    if ($DecodeDnas) {
        & python reverse_engineering/module_research/decode_dnas_spans.py --all-families
        if ($LASTEXITCODE -ne 0) { throw 'Static DNAS instruction decoding failed.' }
        $taskInputImage = 'reverse_engineering/module_research/boot_util_dnas_decoded.elf'
    }
    & python reverse_engineering/asset_research/probe_assets.py
    if ($LASTEXITCODE -ne 0) { throw 'Asset structural probe failed.' }
    New-Item -ItemType Directory -Force -Path $taskProjects | Out-Null
    $taskOutput = Join-Path $taskAnalysis ('decompiled\' + $ProjectName)
    $taskLog = Join-Path $taskAnalysis ($ProjectName + '.log')
    & $taskHeadless $taskProjects $ProjectName -import $taskInputImage -processor 'r5900:LE:32:default' -cspec default -scriptPath $PSScriptRoot -preScript PrepareFrontiers.java -postScript ExportFrontiers.java $taskOutput -max-cpu 4 -analysisTimeoutPerFile 300 -log $taskLog
    if ($LASTEXITCODE -ne 0) { throw 'Ghidra failed. Inspect the log.' }
    if (-not (Test-Path -LiteralPath (Join-Path $taskOutput 'summary.txt'))) { throw 'Ghidra did not produce an export summary. Inspect the log.' }
    & python reverse_engineering/tools/audit_pseudocode.py $taskOutput
    if ($LASTEXITCODE -ne 0) { throw 'Pseudocode caveat audit failed.' }
    Get-Content -LiteralPath (Join-Path $taskOutput 'summary.txt')
    Write-Output ('Analysis pseudocode: ' + (Join-Path $taskOutput 'decompiled.c'))
} finally {
    $env:JAVA_HOME = $taskOldJavaHome
    $env:PATH = $taskOldPath
    Pop-Location
}
