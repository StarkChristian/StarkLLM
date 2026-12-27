# StarkLLM installer for Windows, from the terminal.
#
#   irm https://starkllm.com/install.ps1 | iex
#
# Safer, in two steps (download, read, then run):
#
#   irm https://starkllm.com/install.ps1 -OutFile install.ps1
#   notepad install.ps1
#   & ([scriptblock]::Create((Get-Content -Raw .\install.ps1))) -NoRun    # options: -Version 2.6.1 -NoRun -Quiet
#
# What it does: asks the GitHub API (no token) for the latest stable release of StarkChristian/StarkLLM (or -Version),
# downloads StarkLLM-v<version>-Setup.exe over HTTPS, checks its SHA-256 against the published checksum (SHA256SUMS of
# the release, or the digest GitHub computed for the file) and the SHA-512 in latest.yml, checks the Authenticode
# signature (valid, signed by "Open Source Developer Christian Stark", certificate from Certum, and with one of the
# known signing keys below), and only then runs the
# installer silently for the current user (/S /currentuser: no administrator rights needed). It never turns off a
# security feature: no execution policy change, no SmartScreen or Defender change, no certificate import.
#
# Options: -Version <x.y.z>  install that release instead of the latest one
#          -NoRun            download and verify only; prints where the checked installer is
#          -Quiet            print only errors and the result
# With "irm ... | iex" options cannot be passed; use the environment instead:
#          $env:STARKLLM_VERSION = '2.6.1'; $env:STARKLLM_NORUN = '1'; $env:STARKLLM_QUIET = '1'
#
# Source and tests: https://github.com/StarkChristian/StarkLLM/tree/main/scripts/install (docs/install-terminal.md).
# This file is kept ASCII-only on purpose: Windows PowerShell 5.1 reads files without a byte-order mark as ANSI.

function Install-StarkLLM {
    [CmdletBinding()]
    param(
        [string]$Version = $env:STARKLLM_VERSION,
        [switch]$NoRun,
        [switch]$Quiet
    )

    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'   # Invoke-WebRequest in Windows PowerShell 5.1 is very slow with a progress bar
    if ($env:STARKLLM_NORUN -eq '1') { $NoRun = $true }
    if ($env:STARKLLM_QUIET -eq '1') { $Quiet = $true }

    $repo = 'StarkChristian/StarkLLM'
    # SHA-256 of the signing certificate's public key (GetPublicKey()), one line per known key. The same list is in
    # desktop/signer-pins.js; a renewed certificate's key is added here before it signs a release.
    $KnownKeyPins = @(
        '4f17c2a1a0b8833551bad3416eb0ed90de581a76e47bc58b300525534f341caa'   # Certum Code Signing 2021 CA, 2026-11-16 to 2027-11-16
    )
    $downloadPrefix = "https://github.com/$repo/releases/download/"
    $ua = 'StarkLLM-install-script'
    $german = $false
    try { $german = ((Get-UICulture).TwoLetterISOLanguageName -eq 'de') } catch { }

    # English, or German on a German Windows. German umlauts are written as \u escapes to keep the file ASCII-only.
    function T([string]$en, [string]$de) {
        if (-not ($german -and $de)) { return $en }
        [regex]::Replace($de, '\\u([0-9a-fA-F]{4})', { param($m) [string][char][Convert]::ToInt32($m.Groups[1].Value, 16) })
    }
    function Say([string]$text) { if (-not $Quiet) { Write-Host $text } }
    function Ok([string]$text) { if (-not $Quiet) { Write-Host "  [ok] $text" -ForegroundColor Green } }
    function Fail([string]$text) { throw [System.InvalidOperationException]::new($text) }
    # the CN of a certificate name, whole and unquoted: 'CN="A, B", O=X' -> 'A, B'. Two CNs are not accepted.
    function CommonName([string]$dn) {
        $m = @([regex]::Matches($dn, '(?:^|,)\s*([A-Za-z][A-Za-z0-9.]*)=("(?:[^"]|"")*"|[^,]*)') | Where-Object { $_.Groups[1].Value -eq 'CN' })
        if ($m.Count -ne 1) { return '' }
        $v = $m[0].Groups[2].Value
        if ($v.StartsWith('"')) { $v.Substring(1, $v.Length - 2).Replace('""', '"') } else { $v.Trim() }
    }
    function KeyPin($cert) {
        if (-not $cert) { return '' }
        -join ([Security.Cryptography.SHA256]::Create().ComputeHash($cert.GetPublicKey()) | ForEach-Object { $_.ToString('x2') })
    }
    function GetText([string]$u) {
        $c = Invoke-RestMethod -Uri $u -UserAgent $ua -UseBasicParsing
        if ($c -is [byte[]]) { [Text.Encoding]::UTF8.GetString($c) } else { [string]$c }
    }

    # --- 1. This PC -----------------------------------------------------------------------------------------------
    $onWindows = ($env:OS -eq 'Windows_NT')
    if (-not $onWindows) {
        Fail (T 'This script installs StarkLLM on Windows. On a Mac use: curl -fsSL https://starkllm.com/install.sh | sh' `
                'Dieses Skript installiert StarkLLM unter Windows. Auf dem Mac: curl -fsSL https://starkllm.com/install.sh | sh')
    }
    if (-not [Environment]::Is64BitOperatingSystem) {
        Fail (T 'StarkLLM needs 64-bit Windows 10 or 11.' 'StarkLLM ben\u00f6tigt 64-Bit-Windows 10 oder 11.')
    }
    # Windows PowerShell 5.1 on older .NET may not offer TLS 1.2 by default; GitHub requires it. This only adds TLS 1.2.
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    } catch { }

    # --- 2. Which release ---------------------------------------------------------------------------------------------
    if ($Version) {
        $Version = $Version.Trim().TrimStart('v', 'V')
        if ($Version -notmatch '^\d+\.\d+\.\d+$') {
            Fail (T "-Version must look like 2.6.1 (got '$Version')." "-Version muss wie 2.6.1 aussehen (angegeben: '$Version').")
        }
        $api = "https://api.github.com/repos/$repo/releases/tags/v$Version"
    } else {
        $api = "https://api.github.com/repos/$repo/releases/latest"   # the newest release that is neither draft nor pre-release
    }
    Say (T 'Looking up the StarkLLM release on GitHub...' 'Suche das StarkLLM-Release auf GitHub...')
    try {
        $release = Invoke-RestMethod -Uri $api -UserAgent $ua -Headers @{ 'Accept' = 'application/vnd.github+json' } -UseBasicParsing
    } catch {
        $code = 0
        try { $code = [int]$_.Exception.Response.StatusCode } catch { }
        if ($code -eq 404) {
            Fail (T "Release v$Version was not found on https://github.com/$repo/releases." "Release v$Version wurde auf https://github.com/$repo/releases nicht gefunden.")
        }
        if ($code -eq 403 -or $code -eq 429) {
            Fail (T 'GitHub limits requests without sign-in (60 per hour per address). Wait a while and try again, or download the installer from https://starkllm.com/download.' `
                    'GitHub begrenzt Anfragen ohne Anmeldung (60 pro Stunde und Adresse). Bitte sp\u00e4ter erneut versuchen oder den Installer von https://starkllm.com/download laden.')
        }
        Fail ((T 'Could not reach the GitHub API: ' 'GitHub-API nicht erreichbar: ') + $_.Exception.Message)
    }
    $ver = ([string]$release.tag_name).TrimStart('v')
    if ($release.prerelease) { Say (T "Note: v$ver is a pre-release." "Hinweis: v$ver ist eine Vorabversion.") }
    $name = "StarkLLM-v$ver-Setup.exe"
    $asset = @($release.assets | Where-Object { $_.name -eq $name })[0]
    if (-not $asset) { Fail (T "Release v$ver has no $name." "Release v$ver enth\u00e4lt keine Datei $name.") }
    $url = [string]$asset.browser_download_url
    if (-not $url.StartsWith($downloadPrefix + "v$ver/")) {
        Fail (T "Unexpected download address: $url" "Unerwartete Download-Adresse: $url")
    }

    # --- 3. Expected checksums ----------------------------------------------------------------------------------------
    $expected = $null
    $sumsAsset = @($release.assets | Where-Object { $_.name -eq 'SHA256SUMS' })[0]
    if ($sumsAsset) {
        $sums = GetText $sumsAsset.browser_download_url
        foreach ($line in ($sums -split "`r?`n")) {
            if ($line -match '^\s*([0-9A-Fa-f]{64})\s+\*?(.+?)\s*$' -and $Matches[2] -eq $name) { $expected = $Matches[1].ToLowerInvariant() }
        }
        if (-not $expected) { Fail (T "SHA256SUMS of v$ver has no line for $name." "SHA256SUMS von v$ver enth\u00e4lt keine Zeile f\u00fcr $name.") }
        $source = 'SHA256SUMS'
    }
    if ([string]$asset.digest -match '^sha256:([0-9a-f]{64})$') {
        if ($expected -and $expected -ne $Matches[1]) {
            Fail (T "SHA256SUMS and GitHub disagree about $name. Do not install; please report it to info@starkllm.com." `
                    "SHA256SUMS und GitHub nennen verschiedene Pr\u00fcfsummen f\u00fcr $name. Nicht installieren; bitte an info@starkllm.com melden.")
        }
        if (-not $expected) { $expected = $Matches[1]; $source = 'GitHub' }
    }
    if (-not $expected) {
        Fail (T "No SHA-256 checksum is published for $name, so it cannot be verified." "F\u00fcr $name ist keine SHA-256-Pr\u00fcfsumme ver\u00f6ffentlicht; sie kann nicht gepr\u00fcft werden.")
    }
    $sha512 = $null
    $ymlAsset = @($release.assets | Where-Object { $_.name -eq 'latest.yml' })[0]
    if ($ymlAsset) {
        $yml = GetText $ymlAsset.browser_download_url
        if ($yml -match ('url:\s*' + [regex]::Escape($name) + '\s*\r?\n\s*sha512:\s*(\S+)')) { $sha512 = $Matches[1] }
    }

    # --- 4. Download --------------------------------------------------------------------------------------------------
    $dir = Join-Path ([IO.Path]::GetTempPath()) "StarkLLM-install-$ver"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $file = Join-Path $dir $name
    $mb = [math]::Round([double]$asset.size / 1MB)
    Say (T "Downloading StarkLLM $ver ($mb MB) from GitHub..." "Lade StarkLLM $ver ($mb MB) von GitHub...")
    try {
        Invoke-WebRequest -Uri $url -OutFile $file -UserAgent $ua -UseBasicParsing
    } catch {
        Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
        Fail ((T 'Download failed: ' 'Download fehlgeschlagen: ') + $_.Exception.Message)
    }
    $size = (Get-Item -LiteralPath $file).Length
    if ($asset.size -and $size -ne [long]$asset.size) {
        Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
        Fail (T "The download is incomplete ($size of $($asset.size) bytes). Please try again." "Der Download ist unvollst\u00e4ndig ($size von $($asset.size) Bytes). Bitte erneut versuchen.")
    }

    # --- 5. Verify: checksums -----------------------------------------------------------------------------------------
    $got = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($got -ne $expected) {
        Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
        Fail (T "SHA-256 mismatch for $name (expected $expected, got $got). The file was deleted; it was NOT run." `
                "SHA-256 stimmt nicht f\u00fcr $name (erwartet $expected, erhalten $got). Die Datei wurde gel\u00f6scht und NICHT ausgef\u00fchrt.")
    }
    Ok "SHA-256 $got ($source)"
    if ($sha512) {
        $hex = (Get-FileHash -LiteralPath $file -Algorithm SHA512).Hash
        $bytes = [byte[]]::new($hex.Length / 2)
        for ($i = 0; $i -lt $bytes.Length; $i++) { $bytes[$i] = [Convert]::ToByte($hex.Substring($i * 2, 2), 16) }
        if ([Convert]::ToBase64String($bytes) -ne $sha512) {
            Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
            Fail (T "SHA-512 in latest.yml does not match $name. The file was deleted; it was NOT run." "SHA-512 aus latest.yml passt nicht zu $name. Die Datei wurde gel\u00f6scht und NICHT ausgef\u00fchrt.")
        }
        Ok 'SHA-512 (latest.yml)'
    }

    # --- 6. Verify: Authenticode signature ----------------------------------------------------------------------------
    $sig = Get-AuthenticodeSignature -LiteralPath $file
    $subject = if ($sig.SignerCertificate) { $sig.SignerCertificate.Subject } else { '' }
    $issuer = if ($sig.SignerCertificate) { $sig.SignerCertificate.Issuer } else { '' }
    $badSig = $null
    if ($sig.Status -ne 'Valid') { $badSig = "$($sig.Status): $($sig.StatusMessage)" }
    elseif ((CommonName $subject) -cne 'Open Source Developer Christian Stark') { $badSig = (T 'unexpected signer ' 'unerwarteter Unterzeichner ') + $subject }
    elseif ((CommonName $issuer) -cnotmatch '^Certum Code Signing \d{4} CA$') { $badSig = (T 'unexpected certificate issuer ' 'unerwarteter Zertifikataussteller ') + $issuer }
    elseif ($KnownKeyPins -notcontains (KeyPin $sig.SignerCertificate)) { $badSig = (T 'unknown signing key ' 'unbekannter Signaturschl\u00fcssel ') + (KeyPin $sig.SignerCertificate) }
    if ($badSig) {
        Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
        Fail ((T "The signature of $name is not the expected one, so it was deleted and NOT run: " "Die Signatur von $name ist nicht die erwartete; die Datei wurde gel\u00f6scht und NICHT ausgef\u00fchrt: ") + $badSig)
    }
    $cn = CommonName $subject
    $ca = CommonName $issuer
    $stamp = if ($sig.TimeStamperCertificate) { T ', time-stamped' ', mit Zeitstempel' } else { '' }
    Ok ((T 'Signature valid: ' 'Signatur g\u00fcltig: ') + "$cn ($ca$stamp)")

    if ($NoRun) {
        Write-Host ((T 'Verified installer: ' 'Gepr\u00fcfter Installer: ') + $file)
        Write-Host (T "Install it later with: Start-Process -Wait '$file' -ArgumentList '/S','/currentuser'   (or double-click it)" `
                      "Sp\u00e4ter installieren mit: Start-Process -Wait '$file' -ArgumentList '/S','/currentuser'   (oder doppelklicken)")
        return
    }

    # --- 7. Install (current user, silent) ----------------------------------------------------------------------------
    if (Get-Process -Name 'StarkLLM' -ErrorAction SilentlyContinue) {
        Fail (T "StarkLLM is running. Close it (also in the notification area) and run this again. The verified installer is $file" `
                "StarkLLM l\u00e4uft. Bitte schlie\u00dfen (auch im Infobereich) und erneut ausf\u00fchren. Der gepr\u00fcfte Installer liegt in $file")
    }
    Say (T 'Installing for the current user (no administrator rights needed)...' 'Installiere f\u00fcr den aktuellen Benutzer (ohne Administratorrechte)...')
    $p = Start-Process -FilePath $file -ArgumentList '/S', '/currentuser' -Wait -PassThru
    if ($p.ExitCode -ne 0) {
        Fail (T "The installer ended with code $($p.ExitCode). The verified installer is $file - run it by double-click to see the message." `
                "Der Installer endete mit Code $($p.ExitCode). Der gepr\u00fcfte Installer liegt in $file - per Doppelklick starten, um die Meldung zu sehen.")
    }
    $location = $null
    foreach ($root in 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall', 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall') {
        $entry = Get-ChildItem $root -ErrorAction SilentlyContinue | ForEach-Object { Get-ItemProperty $_.PSPath } |
            Where-Object { $_.DisplayName -like 'StarkLLM*' -and $_.InstallLocation } | Select-Object -First 1
        if ($entry) { $location = $entry.InstallLocation; break }
    }
    if (-not $location) { $location = Join-Path $env:LOCALAPPDATA 'Programs\StarkLLM' }
    $exe = Join-Path $location 'StarkLLM.exe'
    $deadline = (Get-Date).AddMinutes(5)
    while (-not (Test-Path -LiteralPath $exe) -and (Get-Date) -lt $deadline) { Start-Sleep -Seconds 2 }
    if (-not (Test-Path -LiteralPath $exe)) {
        Fail (T "The installer finished, but $exe was not found." "Der Installer ist fertig, aber $exe wurde nicht gefunden.")
    }
    Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host ((T "StarkLLM $ver is installed in " "StarkLLM $ver ist installiert in ") + $location) -ForegroundColor Green
    Write-Host (T "Start it from the Start menu, or run: & '$exe'" "Starten \u00fcber das Startmen\u00fc oder mit: & '$exe'")
}

# Run. As a file (.\install.ps1 -Version 2.6.1) a failure sets exit code 1; with "irm | iex" or a script block it only
# prints the error, so the PowerShell window the user typed into stays open.
try {
    Install-StarkLLM @args
} catch {
    Write-Host ''
    Write-Host "StarkLLM: $($_.Exception.Message)" -ForegroundColor Red
    # only when this file itself runs as a script, never when the code came through iex inside someone else's script
    $me = $MyInvocation.MyCommand
    if ($me.CommandType -eq 'ExternalScript' -and $me.ScriptBlock -and $me.ScriptBlock.ToString().Contains('function Install-StarkLLM')) { exit 1 }
}
