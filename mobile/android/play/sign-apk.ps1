# Signs the release APK from GitHub Actions with the owner's release key, on the owner's PC, for a GitHub release.
# It publishes nothing. The key stays on this PC: nothing here sends it anywhere, and apksigner asks for its password
# itself (it is not stored and not passed on the command line).
#
#   powershell -ExecutionPolicy Bypass -File sign-apk.ps1 -Apk .\app-release-unsigned.apk -Keystore C:\Keys\starkllm-release.jks
#
# The APK is the artifact "starkllm-android-release-apk" of the CI run on main for the release commit; with it comes
# app-release-unsigned.apk.sha256, which this script checks first (-ExpectedSha256 instead, if the file is elsewhere).
# Needs the Android SDK's build-tools (zipalign, apksigner, aapt2) and a JDK; ANDROID_HOME points to the SDK.
#
# Writes to -OutDir (default .\github-release): starkllm-android-<version>.apk, SHA256SUMS.txt and release-notes.md.
param(
    [Parameter(Mandatory = $true)][string]$Apk,
    [Parameter(Mandatory = $true)][string]$Keystore,
    [string]$Alias = "release",
    [string]$ExpectedSha256,
    [string]$ExpectedVersion,
    [string]$OutDir = ".\github-release"
)
$ErrorActionPreference = "Stop"
$package = "com.starkllm.app"

function Find-BuildTool([string]$name) {
    $sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
    if (-not $sdk) { throw "ANDROID_HOME is not set. Install the Android SDK build-tools and set ANDROID_HOME." }
    $dirs = Get-ChildItem (Join-Path $sdk "build-tools") -Directory -ErrorAction SilentlyContinue |
        Sort-Object { [version]($_.Name -replace '[^0-9.].*$', '') } -Descending
    foreach ($d in $dirs) {
        foreach ($file in @("$name.exe", "$name.bat", $name)) {
            $p = Join-Path $d.FullName $file
            if (Test-Path $p) { return $p }
        }
    }
    throw "$name was not found in $sdk\build-tools."
}

function Get-Sha256([string]$path) { (Get-FileHash $path -Algorithm SHA256).Hash.ToLowerInvariant() }

if (-not (Test-Path $Apk)) { throw "APK not found: $Apk" }
if (-not (Test-Path $Keystore)) { throw "Keystore not found: $Keystore" }
$zipalign = Find-BuildTool "zipalign"
$apksigner = Find-BuildTool "apksigner"
$aapt2 = Find-BuildTool "aapt2"

# 1. The APK is the one CI built (its checksum from the same run)
if (-not $ExpectedSha256) {
    $sumFile = "$Apk.sha256"
    if (-not (Test-Path $sumFile)) { $sumFile = Join-Path (Split-Path $Apk) "app-release-unsigned.apk.sha256" }
    if (-not (Test-Path $sumFile)) { throw "No checksum from CI next to the APK; give -ExpectedSha256." }
    $ExpectedSha256 = ((Get-Content $sumFile -TotalCount 1) -split '\s+')[0]
}
if ((Get-Sha256 $Apk) -ne $ExpectedSha256.ToLowerInvariant()) { throw "The APK is not the one CI built (SHA-256 differs)." }

# 2. The app and its version: a release build of com.starkllm.app
$line = & $aapt2 dump badging $Apk | Where-Object { $_ -like "package:*" } | Select-Object -First 1
if ($line -notmatch "name='([^']+)'.*versionCode='(\d+)'.*versionName='([^']+)'") { throw "The APK names no package." }
$name, $code, $version = $Matches[1], $Matches[2], $Matches[3]
if ($name -ne $package) { throw "The APK is $name, not $package." }
if ($version -like "*debug*") { throw "This is a debug build ($version), not a release build." }
if ($ExpectedVersion -and $version -ne $ExpectedVersion) { throw "The APK is version $version, not $ExpectedVersion." }

# 3. Align and sign (apksigner asks for the password), then verify
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$file = "starkllm-android-$version.apk"
$target = Join-Path $OutDir $file
$aligned = Join-Path $OutDir "aligned.tmp.apk"
& $zipalign -f -p 4 $Apk $aligned
if ($LASTEXITCODE -ne 0) { throw "zipalign failed." }
& $apksigner sign --ks $Keystore --ks-key-alias $Alias --out $target $aligned
$signed = $LASTEXITCODE
Remove-Item $aligned -Force
if ($signed -ne 0) { throw "Signing failed." }
Remove-Item "$target.idsig" -Force -ErrorAction SilentlyContinue
$verify = & $apksigner verify --verbose --print-certs $target
if ($LASTEXITCODE -ne 0) { throw "The signature could not be verified." }
$cert = ($verify | Where-Object { $_ -match "^Signer #1 certificate SHA-256 digest:" } | Select-Object -First 1) -replace '^.*digest:\s*', ''
$pretty = (($cert -replace '[^0-9a-fA-F]', '').ToUpperInvariant() -split '(..)' | Where-Object { $_ }) -join ':'

# 4. Checksum and notes for the release page
$hash = Get-Sha256 $target
Set-Content -Path (Join-Path $OutDir "SHA256SUMS.txt") -Value "$hash  $file" -Encoding ascii
@"
# StarkLLM for Android $version

For phones and tablets without Google Play (version $version, build $code).

- File: ``$file``
- SHA-256 of the file: ``$hash``
- Signing certificate (SHA-256): ``$pretty``
- Built by GitHub Actions from the release commit; the unsigned APK's SHA-256 was ``$($ExpectedSha256.ToLowerInvariant())``.

This APK and the app from Google Play are signed differently: Android does not update one with the other. Use one of
them; to switch, remove the app first (its chats and settings on the phone go with it).

Install: copy the file to the phone and open it (Android asks once to allow installs from that app), or from a
computer with USB debugging on: ``adb install $file``. Check the file first: ``certutil -hashfile $file SHA256``
(Windows) or ``sha256sum $file`` (Linux, macOS) must show the SHA-256 above.
"@ | Set-Content -Path (Join-Path $OutDir "release-notes.md") -Encoding utf8

Write-Host "Signed and verified: $target ($version, build $code)"
Write-Host "SHA-256: $hash"
Write-Host "Certificate: $pretty"
Write-Host "Nothing was published. A GitHub release is made only with the owner's OK."
