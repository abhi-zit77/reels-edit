[CmdletBinding()]
param(
    [string]$Destination = (Join-Path $PSScriptRoot 'skills'),
    [string]$PythonPath,
    [switch]$LinkOnly,
    [switch]$List
)

$ErrorActionPreference = 'Stop'
$manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot 'skills.json') | ConvertFrom-Json
$styles = @($manifest.skills.PSObject.Properties | Where-Object { $_.Value.group -ne 'Helper' })
$names = @($manifest.skills.PSObject.Properties.Name) + @($manifest.always)
if ($List) {
    $styles | ForEach-Object { '{0,-29} {1}' -f $_.Name, $_.Value.group }
    Write-Output "$($styles.Count) styles. Shared helpers: motion-toolkit and reels-shared."
    return
}

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE." }
}

function Get-DirectoryPath([string]$Path) {
    [IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)).TrimEnd('\', '/')
}

function Find-Python {
    $candidates = @()
    if ($PythonPath) {
        $candidates += (Get-Command $PythonPath -ErrorAction Stop).Source
    } else {
        if (Get-Command py.exe -ErrorAction SilentlyContinue) {
            foreach ($version in @('-3.12', '-3.11')) {
                # Windows PowerShell 5 can turn a missing launcher's stderr into a terminating error.
                try { $path = & py.exe $version -c 'import sys;print(sys.executable)' 2>$null }
                catch { continue }
                if ($LASTEXITCODE -eq 0 -and $path) { $candidates += $path }
            }
        }
        $candidates += (Get-Command python.exe -ErrorAction SilentlyContinue).Source
        $candidates += Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
    }
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf) -and $candidate -notlike '*\WindowsApps\python.exe') {
            & $candidate -c 'import sys; sys.exit(0 if sys.version_info[:2] in ((3,11),(3,12)) and sys.maxsize > 2**32 else 1)'
            if ($LASTEXITCODE -eq 0) { return $candidate }
        }
    }
    throw 'Install 64-bit Python 3.11 or 3.12, or pass -PythonPath with its full path.'
}

$sourceDir = Get-DirectoryPath (Join-Path $PSScriptRoot 'skills')
$destDir = Get-DirectoryPath $Destination
$pending = @()
foreach ($name in $names) {
    $source = Join-Path $sourceDir $name
    if (!(Test-Path -LiteralPath (Join-Path $source 'SKILL.md') -PathType Leaf)) { throw "Incomplete checkout: $source" }
    if ($destDir -eq $sourceDir) { continue }
    $link = Join-Path $destDir $name
    $existing = Get-Item -Force -LiteralPath $link -ErrorAction SilentlyContinue
    if ($existing) {
        if ($existing.LinkType -ne 'Junction' -or (Get-DirectoryPath (@($existing.Target)[0])) -ne $source) {
            throw "The destination already contains $link. Choose another destination or move your copy first."
        }
    } else { $pending += $name }
}

if (!$LinkOnly) {
    $python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
    if (!(Test-Path -LiteralPath $python)) {
        Invoke-Checked (Find-Python) @('-m', 'venv', (Join-Path $PSScriptRoot '.venv'))
    }
    Invoke-Checked $python @('-m', 'pip', 'install', '-r', (Join-Path $PSScriptRoot 'requirements-windows.txt'))
    Invoke-Checked $python @('-m', 'pip', 'check')
    $node = (Get-Command node.exe -ErrorAction Stop).Source
    Invoke-Checked $node @('-e', 'process.exit(parseInt(process.versions.node,10) >= 22 ? 0 : 1)')
    $npm = (Get-Command npm.cmd -ErrorAction Stop).Source
    Invoke-Checked $npm @('ci', '--prefix', (Join-Path $sourceDir 'reels-shared/windows/renderer'), '--no-fund', '--no-audit')
}

if ($pending.Count) {
    [IO.Directory]::CreateDirectory($destDir) | Out-Null
    foreach ($name in $pending) {
        New-Item -ItemType Junction -Path (Join-Path $destDir $name) -Target (Join-Path $sourceDir $name) -ErrorAction Stop | Out-Null
    }
}
Write-Output "$($styles.Count) styles and $($names.Count - $styles.Count) helpers available in $destDir"
if (!$LinkOnly) {
    & (Join-Path $PSScriptRoot 'reels.ps1') doctor
    if ($LASTEXITCODE -ne 0) { throw 'The runtime checks above need attention.' }
}
