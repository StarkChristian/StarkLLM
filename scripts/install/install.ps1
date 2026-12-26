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
# It also works where PowerShell runs in Constrained Language Mode (App Control, AppLocker): no .NET calls except
# [regex]; checksums come from Get-FileHash, or else from certutil.exe of Windows. If a step is still not allowed there, it stops with a message
# that points to the signed installer on https://starkllm.com/download.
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
        foreach ($m in [regex]::Matches($de, '\\u([0-9a-fA-F]{4})')) { $de = $de.Replace($m.Value, [string][char][int]('0x' + $m.Groups[1].Value)) }
        $de
    }
    function Say([string]$text) { if (-not $Quiet) { Write-Host $text } }
    function Ok([string]$text) { if (-not $Quiet) { Write-Host "  [ok] $text" -ForegroundColor Green } }
    # a plain throw (no .NET type): the marker tells the checks of this script from errors of PowerShell itself
    function Fail([string]$text) { throw ('StarkLLM-stop: ' + $text) }
    # the CN of a certificate name, whole and unquoted: 'CN="A, B", O=X' -> 'A, B'. Two CNs are not accepted.
    function CommonName([string]$dn) {
        $m = @([regex]::Matches($dn, '(?:^|,)\s*([A-Za-z][A-Za-z0-9.]*)=("(?:[^"]|"")*"|[^,]*)') | Where-Object { $_.Groups[1].Value -eq 'CN' })
        if ($m.Count -ne 1) { return '' }
        $v = $m[0].Groups[2].Value
        if ($v.StartsWith('"')) { $v.Substring(1, $v.Length - 2).Replace('""', '"') } else { $v.Trim() }
    }
    # where this script cannot work, the signed installer from the download page still can
    $useSetup = T ' Download the signed installer from https://starkllm.com/download instead and start it by double-click.' `
                  ' Bitte stattdessen den signierten Installer von https://starkllm.com/download laden und per Doppelklick starten.'
    # SHA-256 or SHA-512 of a file, lower-case hex: Get-FileHash, or else certutil.exe of Windows (Get-FileHash may not
    # be allowed in Constrained Language Mode)
    function Hash([string]$path, [string]$alg) {
        try { return (Get-FileHash -LiteralPath $path -Algorithm $alg -ErrorAction Stop).Hash.ToLowerInvariant() } catch { }
        $len = if ($alg -eq 'SHA512') { 128 } else { 64 }
        $out = $null
        try { $out = & (Join-Path $env:SystemRoot 'System32\certutil.exe') -hashfile $path $alg 2>&1 } catch { $out = $_.Exception.Message }
        $hex = @($out | ForEach-Object { ([string]$_) -replace '\s', '' } | Where-Object { $_ -match '^[0-9a-fA-F]+$' -and $_.Length -eq $len })
        if ($LASTEXITCODE -ne 0 -or $hex.Count -ne 1) {
            Fail ((T "The $alg checksum of $path could not be computed (Get-FileHash and certutil were refused or failed: " `
                     "Die $alg-Pr\u00fcfsumme von $path lie\u00df sich nicht berechnen (Get-FileHash und certutil abgelehnt oder fehlgeschlagen: ") + ($out -join ' ') + ').' + $useSetup)
        }
        $hex[0].ToLowerInvariant()
    }
    # the signing key pin: SHA-256 of the certificate's public key. PublicKey.EncodedKeyValue.RawData holds the same
    # bytes as GetPublicKey(), and as a property it is allowed in Constrained Language Mode.
    function KeyPin($cert) {
        if (-not $cert) { return '' }
        $keyFile = Join-Path $dir 'signer-key.bin'
        $key = $cert.PublicKey.EncodedKeyValue.RawData
        if ($PSVersionTable.PSVersion.Major -ge 6) { Set-Content -LiteralPath $keyFile -Value $key -AsByteStream }
        else { Set-Content -LiteralPath $keyFile -Value $key -Encoding Byte }
        try { Hash $keyFile 'SHA256' } finally { Remove-Item -LiteralPath $keyFile -Force -ErrorAction SilentlyContinue }
    }
    # base64 (as in latest.yml) to lower-case hex, in plain PowerShell ([Convert] is not allowed in Constrained Language Mode)
    function Base64Hex([string]$text) {
        $abc = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
        $hex = ''; $acc = 0; $bits = 0
        foreach ($ch in $text.TrimEnd('=').ToCharArray()) {
            $v = $abc.IndexOf($ch)
            if ($v -lt 0) { return '' }
            $acc = (($acc -shl 6) -bor $v) -band 0xFFFF; $bits += 6
            if ($bits -ge 8) { $bits -= 8; $hex += '{0:x2}' -f (($acc -shr $bits) -band 0xFF) }
        }
        $hex
    }
    # a small text file of the release (SHA256SUMS, latest.yml), read as UTF-8 and deleted again
    function GetText([string]$u, [string]$path) {
        Invoke-WebRequest -Uri $u -OutFile $path -UserAgent $ua -UseBasicParsing
        try { Get-Content -Raw -Encoding UTF8 -LiteralPath $path } finally { Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue }
    }
    # Constrained Language Mode: an error of PowerShell itself (a step that is not allowed there) ends with a clear
    # message instead; a download that was not verified is deleted
    trap {
        if (-not $verified -and $file) { Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue }
        if (([string]$_.Exception.Message).StartsWith('StarkLLM-stop: ')) { break }
        if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
            Fail ((T 'PowerShell on this PC runs in a restricted mode (Constrained Language), and a step of this script is not allowed there.' `
                     'PowerShell l\u00e4uft auf diesem PC in einem eingeschr\u00e4nkten Modus (Constrained Language), in dem ein Schritt dieses Skripts nicht erlaubt ist.') + $useSetup + ' Details: ' + $_.Exception.Message)
        }
        break
    }
    $verified = $false
    $file = $null

    # --- 1. This PC -----------------------------------------------------------------------------------------------
    $onWindows = ($env:OS -eq 'Windows_NT')
    if (-not $onWindows) {
        Fail (T 'This script installs StarkLLM on Windows. On a Mac use: curl -fsSL https://starkllm.com/install.sh | sh' `
                'Dieses Skript installiert StarkLLM unter Windows. Auf dem Mac: curl -fsSL https://starkllm.com/install.sh | sh')
    }
    if ("$env:PROCESSOR_ARCHITEW6432 $env:PROCESSOR_ARCHITECTURE" -notmatch 'AMD64|ARM64') {   # 64-bit Windows, also from a 32-bit PowerShell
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

    $temp = if ($env:TMP) { $env:TMP } else { $env:TEMP }
    if (-not $temp) { Fail (T 'No folder for temporary files (TMP or TEMP) is set.' 'Kein Ordner f\u00fcr tempor\u00e4re Dateien (TMP oder TEMP) gesetzt.') }
    $dir = Join-Path $temp "StarkLLM-install-$ver"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null

    # --- 3. Expected checksums ----------------------------------------------------------------------------------------
    $expected = $null
    $sumsAsset = @($release.assets | Where-Object { $_.name -eq 'SHA256SUMS' })[0]
    if ($sumsAsset) {
        $sums = GetText $sumsAsset.browser_download_url (Join-Path $dir 'SHA256SUMS')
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
        $yml = GetText $ymlAsset.browser_download_url (Join-Path $dir 'latest.yml')
        if ($yml -match ('url:\s*' + [regex]::Escape($name) + '\s*\r?\n\s*sha512:\s*(\S+)')) { $sha512 = $Matches[1] }
    }

    # --- 4. Download --------------------------------------------------------------------------------------------------
    $file = Join-Path $dir $name
    $mb = [long]([double]$asset.size / 1MB)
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
    $got = Hash $file 'SHA256'
    if ($got -ne $expected) {
        Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
        Fail (T "SHA-256 mismatch for $name (expected $expected, got $got). The file was deleted; it was NOT run." `
                "SHA-256 stimmt nicht f\u00fcr $name (erwartet $expected, erhalten $got). Die Datei wurde gel\u00f6scht und NICHT ausgef\u00fchrt.")
    }
    Ok "SHA-256 $got ($source)"
    if ($sha512) {
        if ((Base64Hex $sha512) -ne (Hash $file 'SHA512')) {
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
    $verified = $true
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
    $msg = [string]$_.Exception.Message
    if ($msg.StartsWith('StarkLLM-stop: ')) { $msg = $msg.Substring(15) }
    Write-Host "StarkLLM: $msg" -ForegroundColor Red
    # only when this file itself runs as a script, never when the code came through iex inside someone else's script
    $me = $MyInvocation.MyCommand
    if ($me.CommandType -eq 'ExternalScript' -and $me.ScriptBlock -and $me.ScriptBlock.ToString().Contains('function Install-StarkLLM')) { exit 1 }
}
