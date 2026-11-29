param(
    [Parameter(Mandatory)][string]$Release,
    [Parameter(Mandatory)][string]$UpstreamArchive,
    [Parameter(Mandatory)][string]$InputDirectory,
    [Parameter(Mandatory)][string]$BuildDirectory,
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$CMake,
    [Parameter(Mandatory)][string]$Ninja,
    [Parameter(Mandatory)][string]$Nvcc,
    [ValidateRange(1,8)][int]$Jobs = 4
)
$ErrorActionPreference = 'Stop'
$rtx = (Resolve-Path -LiteralPath (Join-Path $Release 'runtime/rtx')).Path
$overlay = Join-Path $PSScriptRoot 'run_local.patch'
$releasePatch = (Get-FileHash -LiteralPath "$rtx/native-c4.patch").Hash.ToLowerInvariant()
if ($releasePatch -ne '0231d587c04eebcd8494e9a1dc3df66a14df27571fdd879acfb36784ee98ba9b') {
    throw 'RefBound RTX native-c4 patch identity differs from the protocol.'
}
& $Python "$rtx/materialize_source.py" --upstream-archive $UpstreamArchive --out $InputDirectory
if ($LASTEXITCODE) { throw 'Pinned source materialization failed.' }
$lf = [Text.UTF8Encoding]::new($false)
foreach ($relativePath in @('source/src/llama-context.cpp','source/src/llama-graph.cpp','worker/worker.cpp')) {
    $path = Join-Path $InputDirectory $relativePath
    $text = [IO.File]::ReadAllText($path).Replace([string][char]13 + [char]10, [string][char]10)
    [IO.File]::WriteAllText($path, $text, $lf)
}
& git -C $InputDirectory apply --check $overlay
if ($LASTEXITCODE) { throw 'RTX study patch does not apply.' }
& git -C $InputDirectory apply $overlay
if ($LASTEXITCODE) { throw 'RTX study patch application failed.' }
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'transaction.inc') -Destination (Join-Path $InputDirectory 'worker')
& "$rtx/build.ps1" -InputDirectory $InputDirectory -OutputDirectory $BuildDirectory -CMake $CMake -Ninja $Ninja -Nvcc $Nvcc -Jobs $Jobs
