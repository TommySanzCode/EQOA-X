param(
    [ValidateSet("disc", "actors", "session", "interface", "sound", "atlas")]
    [string]$Component = "disc"
)
$ErrorActionPreference = "Stop"
$env:RUSTUP_HOME = Join-Path $PSScriptRoot 'local/rustup'
$env:Path = 'C:\msys64\mingw64\bin;' + $env:Path
Push-Location (Join-Path $PSScriptRoot '../..')
try {
    cargo +stable-x86_64-pc-windows-gnu build --release --locked --offline --manifest-path xbox/host/Cargo.toml --bin $Component
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    if ($Component -ne 'session') {
        & (Join-Path $PSScriptRoot "target/release/$Component.exe")
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
} finally { Pop-Location }
