# Run the local server in the foreground. Ctrl+C requests a clean shutdown.
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    Write-Host 'Private world only. Use Start-Server.cmd to include the Xbox listener.'
    & (Join-Path $PSScriptRoot 'gameserver.exe') -world-only -config (Join-Path $PSScriptRoot 'config.yaml')
    if ($LASTEXITCODE -ne 0) { throw "World process exited with code $LASTEXITCODE" }
} finally { Pop-Location }
