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
#
# Everything runs in its own script block: an error is thrown, not "exit", so a window running it through
# "iex" stays open to show the message, and none of the installer's variables stay behind. The one lasting
# change to the session is that TLS 1.2 joins the protocols it may use.

& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    $Repo = 'AbdelrahmanMostafa-Eng/pharaohs'
    $Version = if ($env:PHARAOHS_VERSION) { $env:PHARAOHS_VERSION } else { 'latest' }
    $InstallDir = if ($env:PHARAOHS_INSTALL_DIR) { $env:PHARAOHS_INSTALL_DIR } else { Join-Path $env:LOCALAPPDATA 'Programs\pharaohs' }

    function Say([string]$Message) { Write-Host "pharaohs-install: $Message" }
    function Fail([string]$Message) { throw "pharaohs-install: error: $Message" }

    # Windows 11 on Arm runs the x86_64 build through its x64 emulation (not tested).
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
    $Staged = $null
    try {
        Say "downloading $Asset ($Version)"
        $Download = Join-Path $Temp $Asset
        $Sums = Join-Path $Temp 'SHA256SUMS'
        try { Invoke-WebRequest -UseBasicParsing -Uri "$Base/$Asset" -OutFile $Download }
        catch { Fail "could not download $Base/$Asset. Check the releases at https://github.com/$Repo/releases, or install with Python 3.11+: pipx install git+https://github.com/$Repo" }
        try { Invoke-WebRequest -UseBasicParsing -Uri "$Base/SHA256SUMS" -OutFile $Sums }
        catch { Fail "could not download $Base/SHA256SUMS" }

        $Expected = $null
        foreach ($Line in Get-Content -LiteralPath $Sums) {
            $Parts = $Line.Trim() -split '\s+', 2
            if ($Parts.Count -eq 2 -and $Parts[1].TrimStart('*') -eq $Asset) { $Expected = $Parts[0].ToLowerInvariant(); break }
        }
        if (-not $Expected) { Fail "SHA256SUMS has no entry for $Asset" }
        $Actual = (Get-FileHash -LiteralPath $Download -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($Actual -ne $Expected) { Fail "checksum mismatch for $Asset (expected $Expected, got $Actual); nothing was installed" }
        Say "checksum ok ($Actual)"

        # Stage the checked file beside its final place, prove it runs, then move it over any old copy.
        New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
        $Target = Join-Path $InstallDir 'pharaohs.exe'
        $Old = $null
        $Staged = Join-Path $InstallDir '.pharaohs.new.exe'
        # Copies set aside by earlier upgrades while they ran; one still running stays until its program exits.
        Get-ChildItem -LiteralPath $InstallDir -Filter '.pharaohs.old*.exe' -Force -ErrorAction SilentlyContinue |
            Remove-Item -Force -ErrorAction SilentlyContinue
        Copy-Item -LiteralPath $Download -Destination $Staged -Force
        $Installed = & $Staged --version
        if ($LASTEXITCODE -ne 0) { Fail 'the downloaded executable did not run on this system; nothing was installed' }
        # A running pharaohs.exe (an agent's MCP server, say) cannot be overwritten, but it can be renamed. Each
        # upgrade sets it aside under a name of its own, so a copy still running from an earlier upgrade never blocks.
        if (Test-Path -LiteralPath $Target) {
            $Old = Join-Path $InstallDir ('.pharaohs.old.' + [guid]::NewGuid().ToString('N') + '.exe')
            try { Move-Item -LiteralPath $Target -Destination $Old }
            catch { Fail "could not replace $Target; close the programs using it and run the installer again" }
        }
        Move-Item -LiteralPath $Staged -Destination $Target -Force
        $Staged = $null
        if ($Old) { Remove-Item -LiteralPath $Old -Force -ErrorAction SilentlyContinue }  # still running: removed next time
        Say "installed $Installed to $Target"

        # The user PATH is read and written raw, as REG_EXPAND_SZ, so entries such as %JAVA_HOME%\bin keep working.
        $Key = 'HKCU:\Environment'
        $UserPath = [string](Get-Item -LiteralPath $Key).GetValue('Path', '', 'DoNotExpandEnvironmentNames')
        $Wanted = [Environment]::ExpandEnvironmentVariables($InstallDir).TrimEnd('\')
        $OnPath = @($UserPath -split ';' | Where-Object { $_ -and ([Environment]::ExpandEnvironmentVariables($_).TrimEnd('\') -ieq $Wanted) }).Count -gt 0
        if ($OnPath) {
            # Already there.
        } elseif ($env:PHARAOHS_NO_MODIFY_PATH -eq '1') {
            Say "$InstallDir is not on your PATH; add it yourself, or call $Target directly"
        } else {
            $NewPath = if ($UserPath.Trim(';')) { $UserPath.TrimEnd(';') + ";$InstallDir" } else { $InstallDir }
            Set-ItemProperty -LiteralPath $Key -Name 'Path' -Value $NewPath -Type ExpandString
            # Setting any user variable through .NET tells running programs, such as Explorer, that it changed.
            [Environment]::SetEnvironmentVariable('PHARAOHS_INSTALL_NOTICE', '1', 'User')
            [Environment]::SetEnvironmentVariable('PHARAOHS_INSTALL_NOTICE', $null, 'User')
            $env:Path = "$env:Path;$InstallDir"
            Say "added $InstallDir to your user PATH; open a new terminal to use it"
        }
        Say 'next: in a project, run: pharaohs install --agent NAME   (codex, cursor, gemini-cli ...; on Claude Code, add the plugin)'
    } finally {
        if ($Staged) { Remove-Item -LiteralPath $Staged -Force -ErrorAction SilentlyContinue }
        Remove-Item -LiteralPath $Temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}
