# Downloads one file for a package build, with a few tries when the server or the network fails (503, 504, a cut
# connection). Only the download is tried again: the caller checks the pinned hash afterwards, and a wrong hash stops
# the build at once.
#   & .github/scripts/download.ps1 -Url <url> -OutFile <file> [-Tries 4] [-WaitSeconds 15]
param(
  [Parameter(Mandatory = $true)][string]$Url,
  [Parameter(Mandatory = $true)][string]$OutFile,
  [int]$Tries = 4,
  [int]$WaitSeconds = 15
)
$ErrorActionPreference = 'Stop'
for ($try = 1; $try -le $Tries; $try++) {
  try {
    Remove-Item -LiteralPath $OutFile -Force -ErrorAction SilentlyContinue
    Invoke-WebRequest -Uri $Url -OutFile $OutFile -UseBasicParsing
    if ($try -gt 1) { "downloaded on try $try of ${Tries}: $Url" }
    return
  } catch {
    $why = $_.Exception.Message
    if ($try -ge $Tries) { throw "download failed after $Tries tries: $Url ($why)" }
    $wait = $WaitSeconds * [int][math]::Pow(2, $try - 1)
    Write-Host "::warning::download try $try of $Tries failed: $Url ($why); next try in $wait s"
    Start-Sleep -Seconds $wait
  }
}
