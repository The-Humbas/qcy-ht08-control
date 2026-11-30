[CmdletBinding()]
param(
    [switch]$SkipFrontend
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot

Push-Location $repoRoot
try {
    if (-not $SkipFrontend) {
        Push-Location (Join-Path $repoRoot 'frontend')
        try {
            npm.cmd run build
            if ($LASTEXITCODE -ne 0) {
                throw "Frontend build failed with exit code $LASTEXITCODE"
            }
        }
        finally {
            Pop-Location
        }
    }

    python -c "from pathlib import Path; from backend.icon_builder import ensure_icon_file; ensure_icon_file(Path('assets/app-icon.ico'))"
    if ($LASTEXITCODE -ne 0) {
        throw "Icon generation failed"
    }

    $pyArgs = @(
        '-m', 'PyInstaller',
        '--noconfirm',
        '--clean',
        '--onefile',
        '--windowed',
        '--name', 'QCY-HT08-Control',
        '--icon', 'assets\app-icon.ico',
        '--add-data', 'frontend\dist;frontend\dist',
        '--add-data', 'assets\app-icon.ico;assets',
        '--collect-all', 'webview',
        '--collect-all', 'pythonnet',
        '--collect-all', 'clr_loader',
        '--collect-submodules', 'pystray',
        '--collect-submodules', 'winrt',
        'launch.pyw'
    )

    python @pyArgs
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE"
    }

    $exePath = Join-Path $repoRoot 'dist\QCY-HT08-Control.exe'
    if (-not (Test-Path -LiteralPath $exePath)) {
        throw "Expected executable not found: $exePath"
    }

    $hash = (Get-FileHash -LiteralPath $exePath -Algorithm SHA256).Hash.ToLowerInvariant()
    $sumsPath = Join-Path $repoRoot 'dist\SHA256SUMS.txt'
    [IO.File]::WriteAllLines($sumsPath, @("$hash  QCY-HT08-Control.exe"), [Text.UTF8Encoding]::new($false))

    Write-Host "Built executable: $exePath"
    Write-Host "SHA-256:          $hash"
}
finally {
    Pop-Location
}
