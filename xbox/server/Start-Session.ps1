# Optional separate listener for hosts who run Start-World.ps1.
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    & (Join-Path $PSScriptRoot 'session.exe')
    if ($LASTEXITCODE -ne 0) { throw "Xbox listener exited with code $LASTEXITCODE" }
} finally { Pop-Location }
