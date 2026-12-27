# Prepares the Android app as an APK for a GitHub release, on the owner's PC. It publishes nothing.
#
# The APK is the "signed, universal APK" that Google Play makes from the released bundle (Play Console: Test and
# release > App bundle explorer > the version > Downloads > Signed, universal APK). Google signs it with the app's
# signing key, the same as the app installed from Google Play, so the two update each other. No key is used here.
#
#   powershell -ExecutionPolicy Bypass -File prepare-github-apk.ps1 -Apk .\universal.apk -CertSha256 <SHA-256>
#
# -CertSha256: the app signing key's certificate fingerprint, from Play Console: Test and release > App integrity >
# App signing ("SHA-256 certificate fingerprint"). The script stops if the APK is signed with any other certificate.
# Needs the Android SDK's build-tools (aapt2, apksigner) and a JDK; ANDROID_HOME (or ANDROID_SDK_ROOT) points to the SDK.
#
# Writes to -OutDir (default .\github-release): starkllm-android-<version>.apk, SHA256SUMS.txt and release-notes.md.
param(
    [Parameter(Mandatory = $true)][string]$Apk,
    [Parameter(Mandatory = $true)][string]$CertSha256,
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

function ConvertTo-Fingerprint([string]$text) { ($text -replace '[^0-9a-fA-F]', '').ToLowerInvariant() }

if (-not (Test-Path $Apk)) { throw "APK not found: $Apk" }
$expected = ConvertTo-Fingerprint $CertSha256
if ($expected.Length -ne 64) { throw "-CertSha256 must be a SHA-256 fingerprint (64 hex digits, colons allowed)." }
$aapt2 = Find-BuildTool "aapt2"
$apksigner = Find-BuildTool "apksigner"

# 1. The app and its version
$badging = & $aapt2 dump badging $Apk
if ($LASTEXITCODE -ne 0) { throw "aapt2 could not read the APK." }
$line = $badging | Where-Object { $_ -like "package:*" } | Select-Object -First 1
if ($line -notmatch "name='([^']+)'.*versionCode='(\d+)'.*versionName='([^']+)'") { throw "The APK names no package." }
$name, $code, $version = $Matches[1], $Matches[2], $Matches[3]
if ($name -ne $package) { throw "The APK is $name, not $package." }
if ($version -like "*debug*") { throw "This is a debug build ($version); a release takes the APK from Google Play." }
if ($ExpectedVersion -and $version -ne $ExpectedVersion) { throw "The APK is version $version, not $ExpectedVersion." }

# 2. The signature: valid, and made with the app signing key's certificate (the one Google Play uses)
$verify = & $apksigner verify --verbose --print-certs $Apk
if ($LASTEXITCODE -ne 0) { throw "The APK's signature is not valid." }
# only the app's signers ("Signer #1 ..."): a Play APK also carries Google's source stamp, which is not the app's key
$certs = @($verify | Where-Object { $_ -match "^Signer #\d+ certificate SHA-256 digest:" } |
    ForEach-Object { ConvertTo-Fingerprint (($_ -split "digest:")[1]) } | Select-Object -Unique)
if ($certs.Count -ne 1) { throw "The APK has $($certs.Count) signing certificates; one is expected." }
if ($certs[0] -ne $expected) { throw "The APK is signed with another certificate ($($certs[0])), not the app signing key's." }

# 3. The files for the release
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$file = "starkllm-android-$version.apk"
$target = Join-Path $OutDir $file
Copy-Item $Apk $target -Force
$hash = (Get-FileHash $target -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -Path (Join-Path $OutDir "SHA256SUMS.txt") -Value "$hash  $file" -Encoding ascii
$pretty = ($expected -split '(..)' | Where-Object { $_ }) -join ':'
@"
# StarkLLM for Android $version

The same app as on Google Play (version $version, build $code), for phones and tablets without Google Play.
It is signed with the same key as the Google Play version, so either one updates the other.

- File: ``$file``
- SHA-256 of the file: ``$hash``
- Signing certificate (SHA-256): ``$pretty``

Install: copy the file to the phone and open it (Android asks once to allow installs from that app), or from a
computer with USB debugging on: ``adb install -r $file``. Check the file first: ``certutil -hashfile $file SHA256``
(Windows) or ``sha256sum $file`` (Linux, macOS) must show the SHA-256 above.
"@ | Set-Content -Path (Join-Path $OutDir "release-notes.md") -Encoding utf8

Write-Host "Ready in ${OutDir}: $file ($version, build $code), SHA256SUMS.txt, release-notes.md"
Write-Host "Signature checked: the app signing key's certificate."
Write-Host "Nothing was published. A GitHub release is made only with the owner's OK."
