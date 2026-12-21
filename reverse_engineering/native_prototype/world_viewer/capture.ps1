param(
    [double]$Yaw=35,
    [double]$Pitch=28,
    [double]$Distance=1.55,
    [string]$Name='manual'
)
$ErrorActionPreference='Stop'
if ($Name -notmatch '^[A-Za-z0-9_-]{1,48}$') {throw 'Name must be 1-48 letters, digits, underscores or hyphens'}
$captureFolder=Join-Path $PSScriptRoot 'captures'
New-Item -ItemType Directory -Path $captureFolder -Force | Out-Null
$exe=Join-Path $PSScriptRoot 'bin\world_viewer.exe'
$roomInput=Join-Path $PSScriptRoot 'data\room206.eqw'
$image=Join-Path $captureFolder ($Name+'.bmp')
$stats=Join-Path $captureFolder ($Name+'.json')
# Runs a surface-only command-line renderer; never creates a native window.
& $exe --input $roomInput --capture $image --stats $stats --yaw $Yaw --pitch $Pitch --distance $Distance
if ($LASTEXITCODE -ne 0) {throw "Capture failed with exit code $LASTEXITCODE"}
Write-Output $image
