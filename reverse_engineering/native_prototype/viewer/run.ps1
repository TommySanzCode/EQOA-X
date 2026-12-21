param([switch]$Capture, [switch]$SelfTest, [switch]$Wireframe, [switch]$Source, [ValidateRange(0,11)][int]$Frame=0)
$ErrorActionPreference = 'Stop'
$taskViewerExe = Join-Path $PSScriptRoot 'bin\mesh_viewer.exe'
if (-not (Test-Path -LiteralPath $taskViewerExe)) {
    throw 'Build the viewer first: python -B build.py'
}
$taskViewerArgs = @('--mesh-file', (Join-Path $PSScriptRoot 'data\meshes.eqm'))
$taskViewerArgs += @('--skin-file', (Join-Path $PSScriptRoot 'data\char_animation.eqs'), '--frame', $Frame.ToString())
if ($Source) { $taskViewerArgs += '--source' }
if ($Capture) {
    $taskCaptureFolder = Join-Path $PSScriptRoot 'captures'
    New-Item -ItemType Directory -Path $taskCaptureFolder -Force | Out-Null
    $taskCaptureName = if ($Source) { 'source_manual' } else { 'animation_manual_' + $Frame.ToString('00') }
    if ($Wireframe) { $taskCaptureName += '_wireframe' }
    $taskViewerArgs += @('--capture', (Join-Path $taskCaptureFolder "$taskCaptureName.bmp"), '--stats', (Join-Path $taskCaptureFolder "$taskCaptureName.json"))
}
if ($SelfTest) { $taskViewerArgs += '--self-test' }
if ($Wireframe) { $taskViewerArgs += '--wireframe' }
# The executable finds copied SDL/runtime DLLs beside itself. PATH is unchanged.
& $taskViewerExe @taskViewerArgs
if ($LASTEXITCODE -ne 0) { throw "Viewer exited with code $LASTEXITCODE" }
