param(
    [ValidateSet('LZX', 'XPRESS8K', 'Expand')]
    [string] $Mode = 'LZX'
)

$ErrorActionPreference = 'Stop'
$browserDir = Join-Path $PSScriptRoot 'zen'
$exe = Join-Path $browserDir 'zen.exe'
$engine = Join-Path $browserDir 'xul.dll'
if (!(Test-Path -LiteralPath $exe -PathType Leaf) -or !(Test-Path -LiteralPath $engine -PathType Leaf)) {
    throw 'Place this script next to the extracted Primitive preview zen directory.'
}
$browser = Get-Item -LiteralPath $browserDir
if ($browser.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    throw 'The preview directory must be a regular directory.'
}
Push-Location -LiteralPath $browser.FullName
try {
    $compact = Join-Path $env:SystemRoot 'System32/compact.exe'
    if ($Mode -eq 'Expand') {
        & $compact '/U' '/S' '/A' '/Q' '/EXE' '*'
    } else {
        & $compact '/C' '/S' '/A' '/Q' '/F' ("/EXE:" + $Mode) '*'
    }
    if ($LASTEXITCODE -ne 0) { throw "Windows compact reported exit code $LASTEXITCODE." }
} finally {
    Pop-Location
}
