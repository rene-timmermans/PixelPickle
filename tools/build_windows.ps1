# Builds the Windows program: dist\PixelPickle (folder with PixelPickle.exe), a zip of that folder and the
# installer (Inno Setup). Run on Windows with Python 3.13 (x64) in PATH; Inno Setup 6 is needed for the installer.
# Usage: powershell -ExecutionPolicy Bypass -File tools\build_windows.ps1 [-Python py] [-NoInstaller]
param(
    [string]$Python = "python",
    [switch]$NoInstaller
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Version = (Select-String -Path pixelpickle\__init__.py -Pattern '^__version__ = "(.*)"').Matches[0].Groups[1].Value
Write-Host "PixelPickle $Version"

# separate environment, so only the pinned packages end up in the program
$Venv = Join-Path $Root "build\venv"
if (-not (Test-Path "$Venv\Scripts\python.exe")) { & $Python -m venv $Venv }
$Py = "$Venv\Scripts\python.exe"
& $Py -m pip install --disable-pip-version-check -q -r packaging\windows\requirements.txt
if ($LASTEXITCODE) { throw "pip install failed" }

New-Item -ItemType Directory -Force build, dist | Out-Null
& $Py -I packaging\windows\make_ico.py pixelpickle\data\icons build\pixelpickle.ico
if ($LASTEXITCODE) { throw "icon failed" }

# version resource of PixelPickle.exe (Properties > Details in Explorer)
$Parts = ($Version.Split(".") + @("0", "0", "0"))[0..3] -join ", "
$VersionInfo = @"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($Parts), prodvers=($Parts)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('CompanyName', 'PixelPickle'),
    StringStruct('FileDescription', 'PixelPickle'),
    StringStruct('FileVersion', '$Version'),
    StringStruct('InternalName', 'PixelPickle'),
    StringStruct('LegalCopyright', 'GNU GPL v3'),
    StringStruct('OriginalFilename', 'PixelPickle.exe'),
    StringStruct('ProductName', 'PixelPickle'),
    StringStruct('ProductVersion', '$Version')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])]
)
"@
[IO.File]::WriteAllText((Join-Path $Root "build\version_info.txt"), $VersionInfo)  # UTF-8 without BOM

if (Test-Path dist\PixelPickle) { Remove-Item -Recurse -Force dist\PixelPickle }
& $Py -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller packaging\windows\pixelpickle.spec
if ($LASTEXITCODE) { throw "PyInstaller failed" }
Copy-Item LICENSE dist\PixelPickle\LICENSE.txt
# licenses of the HEIC codec (libheif, libde265, x265), which are bundled in pillow-heif
$HeifInfo = Get-ChildItem "$Venv\Lib\site-packages" -Directory -Filter "pillow_heif-*.dist-info"
$HeifLicenses = $HeifInfo | Get-ChildItem -Recurse -File -Filter "LICENSE*"
if (-not $HeifLicenses) { throw "pillow-heif licenses not found" }
New-Item -ItemType Directory -Force dist\PixelPickle\licenses\pillow-heif | Out-Null
$HeifLicenses | Copy-Item -Destination dist\PixelPickle\licenses\pillow-heif

$Zip = "dist\pixelpickle-$Version-windows-x64.zip"
if (Test-Path $Zip) { Remove-Item $Zip }
Compress-Archive -Path dist\PixelPickle -DestinationPath $Zip
Write-Host $Zip

if (-not $NoInstaller) {
    $Iscc = (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
    if (-not $Iscc) {
        $Iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
                  "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
    }
    if (-not $Iscc) { throw "Inno Setup 6 (ISCC.exe) not found; install it or use -NoInstaller" }
    & $Iscc /Q "/DAppVersion=$Version" "/DAppFiles=$Root\dist\PixelPickle" "/DOutputDir=$Root\dist" packaging\windows\pixelpickle.iss
    if ($LASTEXITCODE) { throw "Inno Setup failed" }
    Write-Host "dist\pixelpickle-$Version-windows-x64-setup.exe"
}
