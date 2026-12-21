param(
    [string]$ProjectName = 'Frontiers_Game_Reproduced',
    [string]$JavaHome = 'C:\Program Files\Android\Android Studio\jbr'
)
$ErrorActionPreference = 'Stop'
$taskWorkspace = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$taskAnalysis = Join-Path $taskWorkspace 'reverse_engineering'
$taskProjects = Join-Path $taskAnalysis 'ghidra_projects'
$taskHeadless = Join-Path $taskAnalysis 'vendor\ghidra_12.1.3_PUBLIC\support\analyzeHeadless.bat'
if ($ProjectName -notmatch '^[A-Za-z0-9_-]+$') { throw 'Use only letters, digits, underscores and hyphens in ProjectName.' }
if (Test-Path -LiteralPath (Join-Path $taskProjects ($ProjectName + '.gpr'))) { throw 'Project already exists; choose a fresh ProjectName.' }
if (-not (Test-Path -LiteralPath $taskHeadless)) { throw 'Portable Ghidra is missing; see vendor/toolchain_provenance.json.' }
if (-not (Test-Path -LiteralPath (Join-Path $JavaHome 'bin\java.exe'))) { throw 'JavaHome must point to the recorded JDK 21.' }
if (-not (Test-Path -LiteralPath (Join-Path $taskAnalysis 'extracted\CLIENT.AUT'))) { throw 'Run the ISO inspection first; see README.md.' }
$taskOldJavaHome = $env:JAVA_HOME
$taskOldPath = $env:PATH
Push-Location $taskWorkspace
try {
    $env:JAVA_HOME = $JavaHome
    $env:PATH = (Join-Path $JavaHome 'bin') + ';' + $env:PATH
    & ./reverse_engineering/module_research/recover_dnas_public_keys.ps1
    & python reverse_engineering/module_research/recover_aut.py
    if ($LASTEXITCODE -ne 0) { throw 'Authored-module recovery failed.' }
    $taskBuilderArgs = @(
        'reverse_engineering/tools/build_game_module_elf.py',
        '--module', 'reverse_engineering/module_research/recovered_AUT/CLIENT.REL',
        '--name', 'CLIENT', '--base', '0x400000', '--text-end', '0x119c00',
        '--text-end-note', 'Inferred from final tailcall at 0x119b90, delay slot at 0x119b94, following padding and data; all bytes retained.',
        '--provider', 'SUPPORT', '0x800000', 'reverse_engineering/module_research/recovered_AUT/SUPPORT.REL', '0xe4f00',
        '--provider', 'MCERR', '0xa00000', 'reverse_engineering/module_research/recovered_AUT/MCERR.REL', '-',
        '--entry-symbol', 'client_main__FPcT0',
        '--out', 'reverse_engineering/game_modules/CLIENT.analysis.elf'
    )
    & python @taskBuilderArgs
    if ($LASTEXITCODE -ne 0) { throw 'Client analysis image construction failed.' }
    $taskOutput = Join-Path $taskAnalysis ('decompiled\' + $ProjectName)
    $taskLog = Join-Path $taskAnalysis ($ProjectName + '.log')
    & $taskHeadless $taskProjects $ProjectName -import reverse_engineering/game_modules/CLIENT.analysis.elf -processor 'r5900:LE:32:default' -cspec default -scriptPath $PSScriptRoot -preScript PrepareFrontiers.java -postScript ExportFrontiers.java $taskOutput -max-cpu 4 -analysisTimeoutPerFile 600 -log $taskLog
    if ($LASTEXITCODE -ne 0) { throw 'Ghidra failed; inspect the log.' }
    if (-not (Test-Path -LiteralPath (Join-Path $taskOutput 'summary.txt'))) { throw 'Ghidra did not produce the expected export.' }
    & python reverse_engineering/tools/audit_pseudocode.py $taskOutput
    if ($LASTEXITCODE -ne 0) { throw 'Pseudocode quality audit failed.' }
    & python reverse_engineering/tools/extract_focus.py (Join-Path $taskOutput 'decompiled.c') (Join-Path $taskOutput 'client_and_assets_focus.c') 'client_main|ParseHSpriteAnimObj|ParseFontObj|ParseCSpriteObj|ParseHSpriteHierarchy|ParseCSpritePlayList|ParseSkinPrimBuffer|ParseCollBuffer|ParseWorld|SetNodeFrame'
    if ($LASTEXITCODE -ne 0) { throw 'Focused export failed.' }
    Get-Content -LiteralPath (Join-Path $taskOutput 'summary.txt')
    Write-Output ('Analysis pseudocode: ' + (Join-Path $taskOutput 'decompiled.c'))
} finally {
    $env:JAVA_HOME = $taskOldJavaHome
    $env:PATH = $taskOldPath
    Pop-Location
}
