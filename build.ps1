[CmdletBinding()]
param([switch]$SkipTests, [string]$Reference)
$ErrorActionPreference = 'Stop'
function Invoke-StudioCommand {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed ($LASTEXITCODE)" }
}
$previousReference = $env:MPS_REFERENCE
if ($Reference) { $Reference = (Resolve-Path -LiteralPath $Reference).Path }
Push-Location -LiteralPath $PSScriptRoot
try {
    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    $uv = Get-Command uv.exe -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath '.tools\bin\uv.exe') {
        Invoke-StudioCommand '.\.tools\bin\uv.exe' @('sync','--locked')
    } elseif ($uv) {
        Invoke-StudioCommand $uv.Source @('sync','--locked')
    } else {
        if (!(Test-Path -LiteralPath $python)) {
            Invoke-StudioCommand 'py' @('-3.12','-m','venv','.venv')
        }
        Invoke-StudioCommand $python @('-m','pip','install','-e','.','-r','requirements-dev.txt')
    }
    Invoke-StudioCommand $python @('-c','import sys; assert sys.version_info[:2]==(3,12)')
    if ($Reference) { $env:MPS_REFERENCE = $Reference }
    if (!$SkipTests) { Invoke-StudioCommand $python @('-m','pytest','-q') }
    Invoke-StudioCommand $python @('-m','PyInstaller','--noconfirm','--clean','studio.spec')
    $exe = Join-Path $PSScriptRoot 'dist\MAX-PUMP Sprite Studio.exe'
    if ($Reference -and !$SkipTests) {
        $proc = Start-Process -FilePath $exe -ArgumentList @('--verify-reference', ('"' + $Reference + '"')) -WindowStyle Hidden -Wait -PassThru
        if ($proc.ExitCode -ne 0) { throw 'Frozen reference test failed' }
    }
    Get-FileHash -LiteralPath $exe -Algorithm SHA256
} finally {
    $env:MPS_REFERENCE = $previousReference
    Pop-Location
}
