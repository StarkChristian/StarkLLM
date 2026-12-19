$ErrorActionPreference='Continue'
$t="$env:RUNNER_TEMP\p"; New-Item -ItemType Directory -Force $t | Out-Null
pip install uv --quiet; uv --version
$env:UV_TOOL_DIR="$t\tools"; $env:UV_TOOL_BIN_DIR="$t\bin"; $env:UV_CACHE_DIR="$t\cache"; $env:UV_PYTHON_INSTALL_DIR="$t\uvpy"; $env:UV_NO_CONFIG='1'; $env:UV_NO_PROGRESS='1'; $env:UV_PYTHON_PREFERENCE='only-system'; $env:UV_PYTHON_DOWNLOADS='never'
function Unsigned($dir){ Get-ChildItem $dir -Recurse -File -Include *.exe,*.dll,*.pyd -ErrorAction SilentlyContinue | Where-Object { (Get-AuthenticodeSignature $_.FullName).Status -ne 'Valid' } }
$idx=(Invoke-RestMethod https://api.nuget.org/v3-flatcontainer/python/index.json).versions
$py=@{}
foreach($m in '3.12','3.14'){
  $v=$idx | Where-Object { $_ -match "^$([regex]::Escape($m))\.\d+$" } | Sort-Object {[version]$_} | Select-Object -Last 1
  curl.exe -sSfL -o "$t\py$m.zip" "https://api.nuget.org/v3-flatcontainer/python/$v/python.$v.nupkg"
  Expand-Archive "$t\py$m.zip" "$t\py$m" -Force
  $py[$m]="$t\py$m\tools\python.exe"
  $sz=[math]::Round((Get-ChildItem "$t\py$m\tools" -Recurse -File | Measure-Object Length -Sum).Sum/1MB)
  "PY $m = $v, zip $([math]::Round((Get-Item "$t\py$m.zip").Length/1MB)) MB, unpacked $sz MB, sha256 $((Get-FileHash "$t\py$m.zip").Hash), signer $((Get-AuthenticodeSignature $py[$m]).SignerCertificate.Subject)"
  "  unsigned in Python: $((Unsigned "$t\py$m\tools").Name -join ', ')"
}
$c=Get-Content desktop/connections/catalog.json -Raw | ConvertFrom-Json
$list=$c.PSObject.Properties | Where-Object { $_.Value -is [array] } | ForEach-Object { $_.Value } | Where-Object { $_.package.runtime -eq 'uv' }
$init='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"probe","version":"1"}}}'
foreach($e in $list){
  $p=$e.package; $name=$p.name -replace '\[.*\]$',''
  "=== $($e.id) $($p.name)==$($p.version) python $($p.python)"
  uv tool install --force --python $py[$p.python] "$($p.name)==$($p.version)" 2>&1 | Select-Object -Last 2
  $env0="$t\tools\$name"; $vp="$env0\Scripts\python.exe"
  "  venv python: $((Get-AuthenticodeSignature $vp).Status) $((Get-AuthenticodeSignature $vp).SignerCertificate.Subject -replace ',.*','')"
  "  unsigned: $((Unsigned $env0 | ForEach-Object { $_.FullName.Substring($env0.Length+1) }) -join ' | ')"
  $ep=Get-ChildItem "$env0\Lib\site-packages\*.dist-info\entry_points.txt" | Select-String "^\s*$([regex]::Escape($p.bin))\s*=\s*(\S+)" | Select-Object -First 1
  $mod,$fn=$ep.Matches[0].Groups[1].Value -split ':'
  "  entry: ${mod}:$fn"
  "  args: $($e.args | ConvertTo-Json -Compress -Depth 5) start: $($e.start | ConvertTo-Json -Compress -Depth 5)"
  $psi=New-Object Diagnostics.ProcessStartInfo $vp
  foreach($a in '-c',"import sys; sys.argv[0]='$($p.bin)'; from $mod import $(($fn -split '\.')[0]); sys.exit($fn())"){ $psi.ArgumentList.Add($a) }
  foreach($a in $e.args){ if($a -is [string] -and $a -notmatch '[\$\{]'){ $psi.ArgumentList.Add($a) } }
  $psi.RedirectStandardInput=$true; $psi.RedirectStandardOutput=$true; $psi.RedirectStandardError=$true; $psi.UseShellExecute=$false; $psi.Environment['PYTHONUTF8']='1'
  try{
    $x=[Diagnostics.Process]::Start($psi); $err=$x.StandardError.ReadToEndAsync(); $x.StandardInput.WriteLine($init); $x.StandardInput.Flush()
    $o=$x.StandardOutput.ReadLineAsync()
    if($o.Wait(40000) -and $o.Result){
      "  ANSWER: $($o.Result.Substring(0,[math]::Min(140,$o.Result.Length)))"
      $mods=@($x.Modules) + @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$($x.Id)" | ForEach-Object { (Get-Process -Id $_.ProcessId).Modules })
      "  loaded unsigned: $(($mods | Where-Object { $_.FileName -and (Get-AuthenticodeSignature $_.FileName).Status -ne 'Valid' } | ForEach-Object ModuleName | Sort-Object -Unique) -join ', ')"
    } else { "  NO ANSWER" }
    taskkill /pid $x.Id /T /F | Out-Null
    if($err.Wait(3000)){ $s=$err.Result.Trim(); if($s){ "  stderr: $(($s.Substring([math]::Max(0,$s.Length-300))) -replace '\s+',' ')" } }
  }catch{ "  ERROR $($_.Exception.Message)" }
}
