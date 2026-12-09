# audiogen installer for Windows. Usage: .\install.ps1 [-AcceptLicenses] [-Skip music]
param([switch]$AcceptLicenses, [string[]]$Skip = @())
$ErrorActionPreference = 'Stop'
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    winget install -e --id astral-sh.uv --silent --accept-package-agreements --accept-source-agreements
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + [Environment]::GetEnvironmentVariable('Path', 'Machine')
}
$a = @(); if ($AcceptLicenses) { $a += '--accept-licenses' }; if ($Skip) { $a += '--skip'; $a += $Skip }
uv run --no-project --with huggingface_hub --with 'mcp<2' --with piper-tts "$PSScriptRoot\setup.py" @a
