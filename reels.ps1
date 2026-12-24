# Wrapper for native PowerShell. All helper arguments are forwarded verbatim.
$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
$gpuPython = Join-Path $PSScriptRoot '.venv/gpu-qa/Scripts/python.exe'
if ($env:REELS_PYTHON) { $python = $env:REELS_PYTHON }
elseif ($env:REELS_DEVICE -eq 'cuda' -and (Test-Path -LiteralPath $gpuPython -PathType Leaf)) { $python = $gpuPython }
if (!(Test-Path -LiteralPath $python)) { throw 'Set up this checkout with .\install.ps1 first.' }
$helpers = Join-Path $PSScriptRoot 'skills/reels-shared/windows'
$mediaDirs = @($env:REELS_FFMPEG_DIR)
if ($env:LOCALAPPDATA) { $mediaDirs += Join-Path $env:LOCALAPPDATA 'podcli/runtime/ffmpeg' }
$mediaDirs += Join-Path $env:USERPROFILE 'AppData/Local/podcli/runtime/ffmpeg'
$originalPath = $env:Path
try {
    $mediaDir = $mediaDirs | Where-Object { $_ -and (Test-Path -LiteralPath (Join-Path $_ 'ffmpeg.exe')) -and (Test-Path -LiteralPath (Join-Path $_ 'ffprobe.exe')) } | Select-Object -First 1
    if ($mediaDir -and ($env:REELS_FFMPEG_DIR -or !(Get-Command ffmpeg.exe -ErrorAction SilentlyContinue) -or !(Get-Command ffprobe.exe -ErrorAction SilentlyContinue))) {
        $env:Path = "$mediaDir;$env:Path"
    }
    $remaining = @($args | Select-Object -Skip 1)
    $command = $args | Select-Object -First 1
    switch ($command) {
        'doctor'   { & $python (Join-Path $helpers 'doctor.py') @remaining }
        'category' { & $python (Join-Path $helpers 'category.py') @remaining }
        'broll'    { & $python (Join-Path $helpers 'broll.py') @remaining }
        'run'      { & $python (Join-Path $helpers 'run.py') @remaining }
        'native'   { & $python (Join-Path $helpers 'run.py') native @remaining }
        'media'    { & $python (Join-Path $helpers 'native_media.py') @remaining }
        'render'   { & $python (Join-Path $helpers 'render_bridge.py') @remaining }
        default    { Write-Output 'reels.ps1 doctor | category | broll | run | native | media | render. Pass --help to a helper for its inputs.'; return }
    }
    $code = $LASTEXITCODE
} finally { $env:Path = $originalPath }
exit $code
