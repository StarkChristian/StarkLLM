# The Windows engine package on a Windows without the Visual C++ Redistributable (#620), run inside Windows Server
# Core by .github/workflows/native-engine-package.yml with the unpacked package at C:\engine. It loads the native
# modules, then starts the engine fully offline and waits for /health. Exit 0: the package needs nothing else.
$ErrorActionPreference = 'Stop'
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0"

# the test proves something only where the runtime is missing, as on the PC of 2.8.1's report
if (Test-Path "$env:SystemRoot\System32\msvcp140.dll") {
  Write-Output "this Windows has msvcp140.dll in System32: the test would prove nothing (use another image)"
  exit 3
}

$py = 'C:\engine\runtime\python.exe'
$modules = 'chromadb_rust_bindings, chromadb, onnxruntime, numpy, pandas, pypdfium2, ctranslate2, tokenizers, cryptography, pydantic_core'
# PyAV (voice input, through faster_whisper) needs avicap32.dll, which every desktop Windows has but Server Core lacks:
# it is tested here only where that DLL exists (the package job tests it on the runner)
if (Test-Path "$env:SystemRoot\System32\avicap32.dll") { $modules += ', av, faster_whisper' } else { Write-Output 'Server Core has no avicap32.dll: av and faster_whisper are left out of this test' }
& $py -c "import $modules; from piper_tts import PiperVoice; print('the native modules load without the Visual C++ Redistributable')"
if ($LASTEXITCODE -ne 0) { Write-Output 'a native module does not load'; exit 1 }

$user = 'C:\user'
New-Item -ItemType Directory -Force "$user\kb" | Out-Null
$env:STARKLLM_STATIC_DIR = 'C:\engine\ui'
$env:KB_DATA_DIR = "$user\kb"
$env:OLLAMA_BASE_URL = 'http://127.0.0.1:11434'
$env:SECRET_KEY = 'ci-only-secret-of-the-clean-windows-test-0123456789'
$env:STARKLLM_OFFLINE = '1'
$p = Start-Process $py -ArgumentList 'C:\engine\backend\serve_native.py', '--port', '8765' -WorkingDirectory $user -PassThru -RedirectStandardOutput "$user\engine.out" -RedirectStandardError "$user\engine.err"
$ok = $false
for ($i = 0; $i -lt 120; $i++) {
  if ($p.HasExited) { break }
  try { $h = Invoke-RestMethod http://127.0.0.1:8765/health; $ok = $true; break } catch { Start-Sleep 2 }
}
Get-Content "$user\engine.err" -Tail 30
if (-not $ok) { Write-Output 'the engine did not answer'; exit 1 }
Write-Output "the engine answers on a Windows without the Visual C++ runtime: $($h | ConvertTo-Json -Compress)"
Stop-Process -Id $p.Id -Force
exit 0
