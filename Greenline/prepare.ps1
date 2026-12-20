#requires -Version 5.1
<#
    Prepare the private x64 Python runtime and, optionally, the HUD.
    Existing installs use the same local paths as the source checkout.
#>
[CmdletBinding()]
param([switch]$WithProfile)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if (-not [Environment]::Is64BitOperatingSystem -or $env:OS -ne 'Windows_NT') {
    throw 'Greenline requires 64-bit Windows.'
}
$cache = Join-Path $PSScriptRoot 'build\downloads'
$runtime = Join-Path $PSScriptRoot 'kit\python-portable'
$python = Join-Path $runtime 'python.exe'
$packages = Join-Path $PSScriptRoot 'kit\atelier\Lib\site-packages'

function Get-GreenlineDownload {
    param([string]$Uri, [string]$File, [string]$Digest)
    if (-not (Test-Path -LiteralPath $File -PathType Leaf)) {
        $folder = [IO.Path]::GetDirectoryName($File)
        [IO.Directory]::CreateDirectory($folder) | Out-Null
        $pending = $File + '.partial'
        Write-Host ('Fetching ' + [IO.Path]::GetFileName($File))
        Invoke-WebRequest -UseBasicParsing -Uri $Uri -OutFile $pending -TimeoutSec 180
        if ((Get-FileHash -LiteralPath $pending -Algorithm SHA256).Hash -ne $Digest) {
            throw "Unexpected SHA-256 for $File"
        }
        [IO.File]::Move($pending, $File)
    }
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash -ne $Digest) {
        throw "Unexpected SHA-256 for $File"
    }
}

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    $archive = Join-Path $cache 'python-3.14.7-embed-amd64.zip'
    Get-GreenlineDownload 'https://www.python.org/ftp/python/3.14.7/python-3.14.7-embed-amd64.zip' $archive 'd297e5ff019966817ad8502465176139f2d3d840fa4ed84b13bed399a6ab1f15'
    Expand-Archive -LiteralPath $archive -DestinationPath $runtime
    $paths = @('python314.zip', '.', '..', '..\atelier\Lib\site-packages', 'import site')
    [IO.File]::WriteAllLines((Join-Path $runtime 'python314._pth'), $paths, [Text.Encoding]::ASCII)
}

$versions = "import sys, numpy, scipy, PIL, source_map; assert sys.version_info[:2]==(3,14) and (numpy.__version__, scipy.__version__, PIL.__version__)==('2.5.5','1.18.1','13.0.0')"
if (-not (Test-Path -LiteralPath (Join-Path $packages 'scipy\__init__.py'))) {
    $wheel = Join-Path $cache 'pip-26.2.1-py3-none-any.whl'
    Get-GreenlineDownload 'https://files.pythonhosted.org/packages/f3/6e/1736e5b4ae2b778ef2f81c47d797de9f891d4d8acb047a24ca37a60294dd/pip-26.2.1-py3-none-any.whl' $wheel '71138adf1f4ca900cdb7d289c21b7494329f2332b6d85f0e1c42108c0384ed3e'
    $pip = "import sys, runpy; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('pip',run_name='__main__')"
    & $python -B -c $pip $wheel --isolated --disable-pip-version-check install --index-url https://pypi.org/simple --no-deps --only-binary=:all: --require-hashes --no-compile --target $packages -r (Join-Path $PSScriptRoot 'requirements.txt')
    if ($LASTEXITCODE) {throw 'Python package installation failed.'}
}
& $python -B -c $versions
if ($LASTEXITCODE) {throw 'Python environment check failed.'}
Write-Host 'Greenline map build dependencies are ready.'

if ($WithProfile) {
    $hud = Join-Path $PSScriptRoot 'config\upstream\lighthud.zip'
    Get-GreenlineDownload 'https://codeload.github.com/Hypnootize/lighthud/zip/a4a35acc8afac804f0719850ff2d4114ffb6ff49' $hud 'd2bf08d4f3358b1b2537439ad410832a6662a9ce5dc34d455d3cee856493af64'
    & $python -B (Join-Path $PSScriptRoot 'config\verify_upstream.py')
    if ($LASTEXITCODE) {throw 'Profile verification failed.'}
    Write-Host 'LightHUD and mastercomfig are ready for a private profile build.'
}
