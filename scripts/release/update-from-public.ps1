# Real in-app update on a throw-away Windows machine (GitHub runner). Never run it on a PC with your own StarkLLM data.
# -Files: the signed files of a release that is not published yet; a server on this machine stands in for GitHub then.
param([string]$From, [string]$To, [switch]$WithoutRuntime, [string]$Files = '')
$ErrorActionPreference = 'Stop'
if (-not $env:GITHUB_ACTIONS) { throw 'only for a throw-away GitHub machine' }
$data = "$env:APPDATA\StarkLLM"; $exe = "$env:LOCALAPPDATA\Programs\StarkLLM\StarkLLM.exe"; $api = 'http://127.0.0.1:5173'
New-Item -ItemType Directory -Force shots, $data | Out-Null
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @'
using System; using System.Text; using System.Runtime.InteropServices;
public static class Win {
  delegate bool Cb(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(Cb c, IntPtr l);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  public static IntPtr Find(string title) { IntPtr r = IntPtr.Zero; EnumWindows((h, l) => { var s = new StringBuilder(300); GetWindowText(h, s, 300); var c = new StringBuilder(100); GetClassName(h, c, 100);
    if (IsWindowVisible(h) && s.ToString() == title && c.ToString() == "#32770") { r = h; return false; } return true; }, IntPtr.Zero); return r; }
}
'@
function Shot($name) {
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds; $p = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  [System.Drawing.Graphics]::FromImage($p).CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size); $p.Save("$PWD\shots\$name.png")
}
function Answer($title, $name, $minutes) {   # waits for the app's question and presses its default button
  $end = (Get-Date).AddMinutes($minutes)
  while ((Get-Date) -lt $end) {
    $h = [Win]::Find($title)
    if ($h -ne [IntPtr]::Zero) { Start-Sleep 2; Shot $name; [Win]::SetForegroundWindow($h) | Out-Null; Start-Sleep 1; [System.Windows.Forms.SendKeys]::SendWait('{ENTER}'); "answered: $name"; return }
    Start-Sleep 2
  }
  Shot "$name-missing"; Get-Content "$data\engine.log" -Tail 60 -ErrorAction SilentlyContinue; throw "the question did not come: $name"
}
function Health { try { Invoke-RestMethod "$api/health" -TimeoutSec 4 } catch { $null } }
function WaitHealth($minutes) { $end = (Get-Date).AddMinutes($minutes); while ((Get-Date) -lt $end) { $h = Health; if ($h) { return $h }; Start-Sleep 5 }; $null }
function Session { $s = node desktop/tools/app-request.js --secret-file "$data\secret.key" --path /api/v1/auth/desktop-session | ConvertFrom-Json; @{ Authorization = "Bearer $($s.access_token)" } }
function Version { (Get-Item $exe).VersionInfo.ProductVersion -replace '\.0$', '' }

$setup = "$env:RUNNER_TEMP\StarkLLM-v$From-Setup.exe"
curl.exe -sSfL -o $setup "https://github.com/StarkChristian/StarkLLM/releases/download/v$From/StarkLLM-v$From-Setup.exe"
if ((Get-AuthenticodeSignature $setup).Status -ne 'Valid') { throw 'the old installer has no valid signature' }
Start-Process $setup -ArgumentList '/S', '/currentuser' -Wait
$end = (Get-Date).AddMinutes(6); while (-not (Test-Path $exe) -and (Get-Date) -lt $end) { Start-Sleep 3 }
Start-Sleep 5; "installed: $(Version)"; if ((Version) -ne $From) { throw 'wrong version installed' }

if ($WithoutRuntime) {
  foreach ($d in 'msvcp140.dll', 'msvcp140_1.dll', 'msvcp140_2.dll', 'vcruntime140.dll', 'vcruntime140_1.dll') {
    $f = "$env:SystemRoot\System32\$d"
    if (Test-Path $f) { takeown.exe /F $f | Out-Null; icacls.exe $f /grant "$($env:USERNAME):F" | Out-Null; Rename-Item $f "$d.off"; "hidden: $d" }
  }
}
$asked = "$PWD\shots\stand-in.log"
if ($Files) {
  $cert = New-SelfSignedCertificate -DnsName 'api.github.com', 'github.com' -CertStoreLocation Cert:\LocalMachine\My -NotBefore (Get-Date).AddDays(-1) -NotAfter (Get-Date).AddDays(30)
  $pfx = "$env:RUNNER_TEMP\stand-in.pfx"
  Export-PfxCertificate $cert -FilePath $pfx -Password (ConvertTo-SecureString 'test' -AsPlainText -Force) | Out-Null
  Import-PfxCertificate $pfx -CertStoreLocation Cert:\LocalMachine\Root -Password (ConvertTo-SecureString 'test' -AsPlainText -Force) | Out-Null
  Add-Content "$env:SystemRoot\System32\drivers\etc\hosts" "`r`n127.0.0.1 api.github.com`r`n127.0.0.1 github.com`r`n"
  ipconfig.exe /flushdns | Out-Null
  $null = Start-Process node -ArgumentList 'scripts/release/release-stand-in.js', "`"$Files`"", $To, "`"$pfx`"", "`"$asked`"" -WindowStyle Hidden -PassThru -RedirectStandardError "$PWD\shots\stand-in-error.txt"
  foreach ($i in 1..60) { if (Test-Path $asked) { break }; Start-Sleep 1 }  # a busy runner needs more than a few seconds
  if (-not (Test-Path $asked)) { Get-Content "$PWD\shots\stand-in-error.txt"; throw 'the stand-in for GitHub did not start' }
  "offered by the stand-in: $((Invoke-RestMethod 'https://api.github.com/repos/StarkChristian/StarkLLM/releases/latest').tag_name)"
}
'{"updateCheck":true}' | Set-Content "$data\settings.json"
# The app offers a release by itself one day after it came out: put the clock two days ahead.
Set-Date (Get-Date).AddDays(2) | Out-Null
Start-Process $exe
# the question of the very first start ("stay online"), answered like a user: the updated app must not ask it again
Answer 'StarkLLM' '0-first-start' 3
$h = WaitHealth $(if ($WithoutRuntime) { 3 } else { 10 })
if ($WithoutRuntime) { if ($h) { '::warning::the old engine started although the runtime is hidden' } else { 'the old engine does not start, as on a fresh Windows' } }
elseif (-not $h) { Shot 'old-engine'; Get-Content "$data\engine.log" -Tail 60; throw 'the old engine did not start' }
if ($h) {
  $a = Session
  $ws = Invoke-RestMethod -Method Post "$api/api/v1/workspaces/" -Headers $a -ContentType 'application/json' -Body '{"name":"Update test"}'
  try { Invoke-RestMethod -Method Post "$api/api/v1/documents/$($ws.id)/ingest-note" -Headers $a -ContentType 'application/json' -Body '{"title":"Letter","content":"Invoice 4711, payable by 3 January 2027: 128.40 EUR."}' | Out-Null; 'note saved' } catch { "::warning::note: $($_.Exception.Message)" }
}
Answer 'StarkLLM update' '1-offer' 4
Start-Sleep 8
Answer 'StarkLLM update' '2-ready' 12
$end = (Get-Date).AddMinutes(10); Start-Sleep 20; Shot '3-installing'
while ((Get-Date) -lt $end) { try { if ((Version) -eq $To) { break } } catch {}; Start-Sleep 5 }
if ($Files) { Get-Content $asked; if (-not (Select-String -Path $asked -Pattern '^200 .*Setup\.exe$')) { throw 'the installer did not come from the stand-in' } }
"version now: $(Version)"; if ((Version) -ne $To) { Shot 'not-updated'; Get-Content "$data\engine.log" -Tail 60; throw "still $(Version)" }
if ((Get-AuthenticodeSignature $exe).Status -ne 'Valid') { throw 'the new program has no valid signature' }
$end = (Get-Date).AddMinutes(10); $v = $null
while ((Get-Date) -lt $end) { if (Health) { try { $v = Invoke-RestMethod "$api/api/v1/version" } catch {}; if ("$($v.version)" -eq $To) { break } }; Start-Sleep 5 }
Shot '4-after'; if ([Win]::Find('StarkLLM') -ne [IntPtr]::Zero) { '::warning::a question of the app is open after the update' }
"engine: $($v | ConvertTo-Json -Compress)"
if ("$($v.version)" -ne $To) { Get-Content "$data\engine.log" -Tail 60; Get-Content "$data\engine-native.log" -Tail 30 -ErrorAction SilentlyContinue; throw 'the new engine does not answer (StarkLLM did not come back by itself)' }
if ($h) {
  $names = (Invoke-RestMethod "$api/api/v1/workspaces/" -Headers (Session)).name
  "workspaces: $($names -join ', ')"; if ($names -notcontains 'Update test') { throw 'the workspace is gone' }
  $copy = Get-ChildItem "$data\backups\starkllm-$From-*.db" -ErrorAction SilentlyContinue
  if (-not $copy) { throw 'no copy of the database was made before the update' }; "copy: $($copy.Name) $($copy.Length) bytes"
}
"PASS: $From -> $To from inside the app$(if ($WithoutRuntime) { ', without the C++ runtime' })"
