# Pharaohs installer for Windows (PowerShell 5.1 or 7).
#
#   powershell -ExecutionPolicy ByPass -c "irm https://pharaohs-agents.vercel.app/install.ps1 | iex"
#
# Read it first if you like (it is short): it downloads one executable from the project's GitHub Releases,
# checks it against the release's SHA256SUMS, copies it into a folder under your user profile and adds that
# folder to your user PATH. No administrator rights, no telemetry.
#
# Settings (environment variables):
#   PHARAOHS_VERSION         a release tag such as v1.0.0 (default: the latest release)
#   PHARAOHS_INSTALL_DIR     where to put pharaohs.exe (default: %LOCALAPPDATA%\Programs\pharaohs)
#   PHARAOHS_NO_MODIFY_PATH  set to 1 to leave your PATH alone
#   PHARAOHS_DOWNLOAD_URL    a folder holding the release files, for mirrors and tests

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$Repo = 'AbdelrahmanMostafa-Eng/pharaohs'
$Version = if ($env:PHARAOHS_VERSION) { $env:PHARAOHS_VERSION } else { 'latest' }
$InstallDir = if ($env:PHARAOHS_INSTALL_DIR) { $env:PHARAOHS_INSTALL_DIR } else { Join-Path $env:LOCALAPPDATA 'Programs\pharaohs' }

function Say([string]$Message) { Write-Host "pharaohs-install: $Message" }
function Fail([string]$Message) { Write-Host "pharaohs-install: error: $Message" -ForegroundColor Red; exit 1 }

# Windows on Arm runs the x86_64 build through its built-in emulation.
$Asset = 'pharaohs-windows-x86_64.exe'

if ($env:PHARAOHS_DOWNLOAD_URL) {
    $Base = $env:PHARAOHS_DOWNLOAD_URL.TrimEnd('/')
} elseif ($Version -eq 'latest') {
    $Base = "https://github.com/$Repo/releases/latest/download"
} else {
    $Base = "https://github.com/$Repo/releases/download/$Version"
}

$Temp = Join-Path ([IO.Path]::GetTempPath()) ("pharaohs-" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $Temp | Out-Null
try {
    Say "downloading $Asset ($Version)"
    $Download = Join-Path $Temp $Asset
    $Sums = Join-Path $Temp 'SHA256SUMS'
    try { Invoke-WebRequest -UseBasicParsing -Uri "$Base/$Asset" -OutFile $Download } catch { Fail "could not download $Base/$Asset. Check the releases at https://github.com/$Repo/releases, or install with Python 3.11+: pipx install git+https://github.com/$Repo" }
    try { Invoke-WebRequest -UseBasicParsing -Uri "$Base/SHA256SUMS" -OutFile $Sums } catch { Fail "could not download $Base/SHA256SUMS" }

    $Expected = $null
    foreach ($Line in Get-Content -LiteralPath $Sums) {
        $Parts = $Line.Trim() -split '\s+', 2
        if ($Parts.Count -eq 2 -and $Parts[1].TrimStart('*') -eq $Asset) { $Expected = $Parts[0].ToLowerInvariant(); break }
    }
    if (-not $Expected) { Fail "SHA256SUMS has no entry for $Asset" }
    $Actual = (Get-FileHash -LiteralPath $Download -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($Actual -ne $Expected) { Fail "checksum mismatch for $Asset (expected $Expected, got $Actual); nothing was installed" }
    Say "checksum ok ($Actual)"

    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    $Target = Join-Path $InstallDir 'pharaohs.exe'
    Move-Item -LiteralPath $Download -Destination $Target -Force
    $Installed = & $Target --version
    if ($LASTEXITCODE -ne 0) { Fail 'the installed executable did not run' }
    Say "installed $Installed to $Target"

    $UserPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    $OnPath = @($UserPath -split ';' | Where-Object { $_ -and ($_.TrimEnd('\') -ieq $InstallDir.TrimEnd('\')) }).Count -gt 0
    if ($OnPath) {
        # Already there.
    } elseif ($env:PHARAOHS_NO_MODIFY_PATH -eq '1') {
        Say "$InstallDir is not on your PATH; add it yourself, or call $Target directly"
    } else {
        $NewPath = if ($UserPath) { "$UserPath;$InstallDir" } else { $InstallDir }
        [Environment]::SetEnvironmentVariable('Path', $NewPath, 'User')
        $env:Path = "$env:Path;$InstallDir"
        Say "added $InstallDir to your user PATH; open a new terminal to use it"
    }
    Say 'next: cd into a project and run: pharaohs install --agent claude-code   (or codex, cursor, gemini-cli ...)'
} finally {
    Remove-Item -LiteralPath $Temp -Recurse -Force -ErrorAction SilentlyContinue
}
