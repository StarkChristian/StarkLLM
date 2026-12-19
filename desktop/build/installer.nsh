; StarkLLM additions to the electron-builder NSIS installer.
;
; Found on a real Windows 11 PC with Smart App Control on (9 Nov 2026): the update 2.0.7 -> 2.0.8 stopped with
; "The old application files could not be uninstalled ...: 2". Before an update the installer runs the uninstaller of the
; old version; that uninstaller finds and closes the running app with a helper DLL, and Smart App Control can block
; unsigned DLLs ("Part of this app has been blocked"). The old uninstaller then gives up with code 2 and the update ends.
;
; 1. If the old uninstaller fails, the installer closes StarkLLM itself and installs over the old files instead of
;    stopping. Chats, documents and settings are in %APPDATA%\StarkLLM and are not touched either way.
; 2. Closing the running app uses only built-in NSIS commands (no plugin DLL), so the next update does not depend on them.

!macro starkllmCloseApp
  ; taskkill is part of Windows and signed by Microsoft; SW_HIDE: no console window during the update
  ExecShellWait "open" "$SYSDIR\taskkill.exe" '/f /t /im "${APP_EXECUTABLE_FILENAME}"' SW_HIDE
  Sleep 1500
!macroend

!macro customCheckAppRunning
  !insertmacro starkllmCloseApp
!macroend

!macro starkllmOldUninstallerResult
  ${If} ${Errors}
    DetailPrint "The old uninstaller could not be started; installing over the old files."
  ${ElseIf} $R0 != 0
    DetailPrint "The old uninstaller ended with code $R0; installing over the old files."
    !insertmacro starkllmCloseApp
  ${EndIf}
  ClearErrors
!macroend

!macro customUnInstallCheck
  !insertmacro starkllmOldUninstallerResult
!macroend

!macro customUnInstallCheckCurrentUser
  !insertmacro starkllmOldUninstallerResult
!macroend

; "Open with" in Explorer (docs/open-with.md). StarkLLM is listed for these types and nothing else changes:
;   - only a value with our own name is added to <type>\OpenWithProgids; the default value of a type, its UserChoice and
;     the entries of other programs are never written;
;   - our own key StarkLLM.OpenFile says which name Windows shows and which program is started with the file.
; SHCTX is HKEY_CURRENT_USER or, for an installation for all users, HKEY_LOCAL_MACHINE.
; Keep the types equal to EXTENSIONS in desktop/open-with.js.
!define STARKLLM_OPEN_ID "StarkLLM.OpenFile"
!define STARKLLM_OPEN_NAME "Lucy by StarkLLM"

!macro starkllmEachOpenType MACRO
  !insertmacro ${MACRO} "pdf"
  !insertmacro ${MACRO} "docx"
  !insertmacro ${MACRO} "txt"
  !insertmacro ${MACRO} "md"
  !insertmacro ${MACRO} "png"
  !insertmacro ${MACRO} "jpg"
  !insertmacro ${MACRO} "jpeg"
  !insertmacro ${MACRO} "webp"
  !insertmacro ${MACRO} "tif"
  !insertmacro ${MACRO} "tiff"
!macroend

!macro starkllmAddOpenType EXT
  WriteRegNone SHCTX "Software\Classes\.${EXT}\OpenWithProgids" "${STARKLLM_OPEN_ID}"
!macroend

; only our own value: the key of the type stays, other programs use it
!macro starkllmRemoveOpenType EXT
  DeleteRegValue SHCTX "Software\Classes\.${EXT}\OpenWithProgids" "${STARKLLM_OPEN_ID}"
!macroend

; Explorer reads the list again (SHCNE_ASSOCCHANGED)
!macro starkllmTellExplorer
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
!macroend

!macro starkllmRemoveOpenWith
  !insertmacro starkllmEachOpenType starkllmRemoveOpenType
  DeleteRegKey SHCTX "Software\Classes\${STARKLLM_OPEN_ID}"
!macroend

!macro customInstall
  !insertmacro starkllmRemoveOpenWith
  WriteRegStr SHCTX "Software\Classes\${STARKLLM_OPEN_ID}\DefaultIcon" "" "$INSTDIR\${APP_EXECUTABLE_FILENAME},0"
  WriteRegStr SHCTX "Software\Classes\${STARKLLM_OPEN_ID}\Application" "ApplicationName" "${STARKLLM_OPEN_NAME}"
  WriteRegStr SHCTX "Software\Classes\${STARKLLM_OPEN_ID}\shell\open" "FriendlyAppName" "${STARKLLM_OPEN_NAME}"
  WriteRegStr SHCTX "Software\Classes\${STARKLLM_OPEN_ID}\shell\open\command" "" '"$INSTDIR\${APP_EXECUTABLE_FILENAME}" "%1"'
  !insertmacro starkllmEachOpenType starkllmAddOpenType
  !insertmacro starkllmTellExplorer
!macroend

; also before an update: the new version writes its own entries again
!macro customUnInstall
  !insertmacro starkllmRemoveOpenWith
  !insertmacro starkllmTellExplorer
!macroend
