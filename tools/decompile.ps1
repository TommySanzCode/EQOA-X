param(
    [ValidateSet("Frontiers","NTGUI2")][string]$Target = "Frontiers",
    [switch]$Leaves,
    [string]$ProjectName = "",
    [string]$JavaHome = "C:\Program Files\Zulu\zulu-25"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
if (!$ProjectName) { $ProjectName = "Disc_$Target" }
if ($ProjectName -notmatch '^[A-Za-z0-9_-]+$') { throw "Unsafe project name" }
$Output = Join-Path $Root "decompiled\$Target"
$Listing = Join-Path $Root "disassembly\$Target"
$Projects = Join-Path $Root 'analysis\projects'
$Tool = Join-Path $Root 'reverse_engineering\vendor\ghidra_12.1.3_PUBLIC\support\analyzeHeadless.bat'
$Scripts = Join-Path $Root 'tools\ghidra'
$Local = Join-Path $Root "analysis\ghidra_$Target"
if (!$Leaves -and (Test-Path "$Projects\$ProjectName.gpr")) { throw "Use a new -ProjectName to preserve previous runs" }
if (!(Test-Path "$JavaHome\bin\javac.exe")) { throw "Set -JavaHome to a JDK 21+ directory" }
$Original = @{}
foreach ($VarName in 'JAVA_HOME','PATH','APPDATA','LOCALAPPDATA','USERPROFILE','JAVA_TOOL_OPTIONS') {
    $Original[$VarName] = [Environment]::GetEnvironmentVariable($VarName)
}
Push-Location $Root
try {
    foreach ($Dir in $Projects,$Output,$Listing,$Local) {
        New-Item -ItemType Directory -Force -Path $Dir | Out-Null
    }
    $env:JAVA_HOME = $JavaHome
    $env:PATH = "$JavaHome\bin;" + $env:PATH
    $env:APPDATA = $env:LOCALAPPDATA = $env:USERPROFILE = $Local
    $env:JAVA_TOOL_OPTIONS = '-Duser.home="' + $Local + '"'
    $InputPath = 'analysis\Frontiers.elf'
    $Prep = @('-preScript','PrepareDisc.java')
    if ($Target -eq 'Frontiers') { $Prep += (Join-Path $Root 'analysis\function_seeds.tsv') }
    else { $InputPath = 'extracted\NTGUI2.ELF' }
    $Paths = $Scripts + ';' + (Join-Path $Root 'reverse_engineering\tools')
    $Started = [DateTime]::UtcNow.AddSeconds(-1)
    function Test-NewExportFile([string]$File) {
        (Test-Path -LiteralPath $File) -and ((Get-Item -LiteralPath $File).LastWriteTimeUtc -gt $Started)
    }
    if ($Leaves) {
        & python -B tools/gap_candidates.py $Target
        if ($LASTEXITCODE -ne 0) { throw 'Gap selection failed' }
        $Program = Split-Path $InputPath -Leaf
        $Hints = Join-Path $Root "analysis\${Target}_gaps.tsv"
        & $Tool $Projects $ProjectName -process $Program -readOnly -noanalysis -scriptPath $Scripts -postScript RecoverLeaves.java $Hints $Output -max-cpu 3 -log "$Local\leaves.log" -scriptlog "$Local\leaves_scripts.log"
        if ($LASTEXITCODE -ne 0 -or !(Test-NewExportFile "$Output\leaves.tsv") -or
            !(Test-NewExportFile "$Local\leaves_scripts.log") -or
            (Get-Content "$Local\leaves_scripts.log" -Tail 1) -notmatch 'Supplemental candidates exported') {
            throw 'Gap analysis failed'
        }
        return
    }
    & $Tool $Projects $ProjectName -import $InputPath -processor 'r5900:LE:32:default' -cspec default -scriptPath $Paths @Prep -postScript ListDisc.java $Listing -postScript ExportFrontiers.java $Output -max-cpu 4 -analysisTimeoutPerFile 1000 -log "$Local\headless.log" -scriptlog "$Local\scripts.log"
    if ($LASTEXITCODE -ne 0 -or !(Test-NewExportFile "$Listing\counts.txt") -or
        !(Test-NewExportFile "$Output\summary.txt") -or
        !(Select-String -Path "$Output\summary.txt" -Pattern '^cancelled=false$' -Quiet)) {
        throw "Incomplete Ghidra export. See $Local"
    }
    Get-Content "$Listing\counts.txt","$Output\summary.txt"
    & python -B reverse_engineering/tools/audit_pseudocode.py $Output
    if ($LASTEXITCODE -ne 0) { throw 'Pseudocode audit failed' }
} finally {
    foreach ($Pair in $Original.GetEnumerator()) {
        [Environment]::SetEnvironmentVariable($Pair.Key, $Pair.Value)
    }
    Pop-Location
}
