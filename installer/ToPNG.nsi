Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "Sections.nsh"
!include "FileFunc.nsh"
!include "x64.nsh"

!define APPNAME "TO PNG"
!define VERSION "1.0.1"
!define UNINSTKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ToPNG"
!define APPKEY "Software\ToPNG"
; Windows 11 shows the compact menu unless this COM class is overridden with an empty server.
!define CLASSICMENU "Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}"

Name "${APPNAME}"
OutFile "..\build\ToPNG-Setup.exe"
BrandingText "${APPNAME} ${VERSION}"
; Per-user install: no admin prompt, and Explorer reads per-user menu entries from HKCU.
RequestExecutionLevel user
; Fixed folder. The uninstaller removes it, so it must never be a folder that holds other files.
InstallDir "$LOCALAPPDATA\Programs\ToPNG"
SetCompressor /SOLID lzma

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${APPNAME}"
VIAddVersionKey "FileDescription" "${APPNAME} Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "See THIRD-PARTY.txt for included components"

!define MUI_ICON "..\assets\icon.ico"
!define MUI_UNICON "..\assets\icon.ico"
!define MUI_ABORTWARNING
!define MUI_COMPONENTSPAGE_SMALLDESC

!define MUI_WELCOMEPAGE_TITLE "Set up ${APPNAME}"
!define MUI_WELCOMEPAGE_TEXT "${APPNAME} adds one item to the right-click menu of image files.$\r$\n$\r$\nSelect one or more images (HEIC, JPG, WebP, AVIF, TIFF, PSD, RAW and more), right-click, and choose TO PNG. A full-quality PNG appears next to each file. No window opens.$\r$\n$\r$\nNo administrator rights are needed."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TITLE "${APPNAME} is ready"
!define MUI_FINISHPAGE_TEXT "Select image files in File Explorer, right-click, and choose TO PNG.$\r$\n$\r$\nTo remove it, open Settings > Apps > Installed apps > TO PNG > Uninstall."
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

Var RestartExplorer

!macro ForEachExt M
  !insertmacro ${M} ".heic"
  !insertmacro ${M} ".heif"
  !insertmacro ${M} ".hif"
  !insertmacro ${M} ".avif"
  !insertmacro ${M} ".jxl"
  !insertmacro ${M} ".jpg"
  !insertmacro ${M} ".jpeg"
  !insertmacro ${M} ".jpe"
  !insertmacro ${M} ".jfif"
  !insertmacro ${M} ".webp"
  !insertmacro ${M} ".gif"
  !insertmacro ${M} ".bmp"
  !insertmacro ${M} ".dib"
  !insertmacro ${M} ".tif"
  !insertmacro ${M} ".tiff"
  !insertmacro ${M} ".ico"
  !insertmacro ${M} ".cur"
  !insertmacro ${M} ".jp2"
  !insertmacro ${M} ".j2k"
  !insertmacro ${M} ".tga"
  !insertmacro ${M} ".dds"
  !insertmacro ${M} ".qoi"
  !insertmacro ${M} ".psd"
  !insertmacro ${M} ".psb"
  !insertmacro ${M} ".exr"
  !insertmacro ${M} ".hdr"
  !insertmacro ${M} ".svg"
  !insertmacro ${M} ".svgz"
  !insertmacro ${M} ".pcx"
  !insertmacro ${M} ".ppm"
  !insertmacro ${M} ".pgm"
  !insertmacro ${M} ".pbm"
  !insertmacro ${M} ".pnm"
  !insertmacro ${M} ".dng"
  !insertmacro ${M} ".cr2"
  !insertmacro ${M} ".cr3"
  !insertmacro ${M} ".crw"
  !insertmacro ${M} ".nef"
  !insertmacro ${M} ".nrw"
  !insertmacro ${M} ".arw"
  !insertmacro ${M} ".srf"
  !insertmacro ${M} ".sr2"
  !insertmacro ${M} ".orf"
  !insertmacro ${M} ".rw2"
  !insertmacro ${M} ".raf"
  !insertmacro ${M} ".pef"
  !insertmacro ${M} ".srw"
  !insertmacro ${M} ".x3f"
  !insertmacro ${M} ".3fr"
  !insertmacro ${M} ".iiq"
  !insertmacro ${M} ".erf"
  !insertmacro ${M} ".kdc"
  !insertmacro ${M} ".mrw"
  !insertmacro ${M} ".raw"
!macroend

!macro AddVerb EXT
  WriteRegStr HKCU "Software\Classes\SystemFileAssociations\${EXT}\shell\ToPNG" "" "TO PNG"
  WriteRegStr HKCU "Software\Classes\SystemFileAssociations\${EXT}\shell\ToPNG" "Icon" "$INSTDIR\ToPNG.exe,0"
  ; The default model hides the item when more than 15 files are selected.
  WriteRegStr HKCU "Software\Classes\SystemFileAssociations\${EXT}\shell\ToPNG" "MultiSelectModel" "Player"
  WriteRegStr HKCU "Software\Classes\SystemFileAssociations\${EXT}\shell\ToPNG\command" "" '"$INSTDIR\ToPNG.exe" "%1"'
!macroend

!macro DelVerb EXT
  DeleteRegKey HKCU "Software\Classes\SystemFileAssociations\${EXT}\shell\ToPNG"
!macroend

!macro RestartExplorer
  nsExec::Exec '"$SYSDIR\taskkill.exe" /f /im explorer.exe'
  Pop $0
  Sleep 1000
  Exec '"$WINDIR\explorer.exe"'
!macroend


Section "TO PNG (required)" SecMain
  SectionIn RO
  StrCpy $RestartExplorer 0
  ; A running copy would lock ToPNG.exe during an upgrade.
  nsExec::Exec '"$SYSDIR\taskkill.exe" /f /im ToPNG.exe'
  Pop $0

  SetOutPath "$INSTDIR"
  File "payload\ToPNG.exe"
  File "payload\THIRD-PARTY.txt"
  SetOutPath "$INSTDIR\magick"
  File "payload\magick\*.*"

  ; Files left by the earlier script-based version.
  Delete "$LOCALAPPDATA\ToPNG\ToPNG.exe"
  Delete "$LOCALAPPDATA\ToPNG\magick.path"

  !insertmacro ForEachExt AddVerb

  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${APPKEY}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTKEY}" "Publisher" "${APPNAME}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayIcon" "$INSTDIR\ToPNG.exe,0"
  WriteRegStr HKCU "${UNINSTKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINSTKEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegDWORD HKCU "${UNINSTKEY}" "EstimatedSize" "$0"
SectionEnd

Section "Show TO PNG on the first right-click" SecClassic
  ClearErrors
  ReadRegStr $0 HKCU "${CLASSICMENU}\InprocServer32" ""
  ; Only take ownership if the full menu was not already turned on, so uninstall restores
  ; exactly what was there before.
  ${If} ${Errors}
    WriteRegStr HKCU "${CLASSICMENU}\InprocServer32" "" ""
    WriteRegDWORD HKCU "${APPKEY}" "SetClassicMenu" 1
    StrCpy $RestartExplorer 1
  ${EndIf}
SectionEnd

Section "-Finish"
  ; Reinstalling with the option cleared undoes the change this installer made earlier.
  ${IfNot} ${SectionIsSelected} ${SecClassic}
    ReadRegDWORD $0 HKCU "${APPKEY}" "SetClassicMenu"
    ${If} $0 == 1
      DeleteRegKey HKCU "${CLASSICMENU}"
      DeleteRegValue HKCU "${APPKEY}" "SetClassicMenu"
      StrCpy $RestartExplorer 1
    ${EndIf}
  ${EndIf}
  ; SHCNE_ASSOCCHANGED makes Explorer reload menu entries without a restart.
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
  ${If} $RestartExplorer == 1
    DetailPrint "Restarting File Explorer to apply the full right-click menu..."
    !insertmacro RestartExplorer
  ${EndIf}
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecMain} "The TO PNG right-click item and the image engine (ImageMagick) it uses."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecClassic} "Windows 11 hides extra items under $\"Show more options$\". This brings back the full right-click menu for all files, so TO PNG shows at once. File Explorer restarts one time. Uninstalling puts the compact menu back."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "${APPNAME} needs 64-bit Windows."
    Abort
  ${EndIf}
  ; The classic-menu option only means something on Windows 11 (build 22000 and later).
  ReadRegStr $0 HKLM "SOFTWARE\Microsoft\Windows NT\CurrentVersion" "CurrentBuildNumber"
  ${If} $0 < 22000
    !insertmacro UnselectSection ${SecClassic}
    SectionSetText ${SecClassic} ""
  ${EndIf}
FunctionEnd

Section "Uninstall"
  nsExec::Exec '"$SYSDIR\taskkill.exe" /f /im ToPNG.exe'
  Pop $0

  !insertmacro ForEachExt DelVerb

  ReadRegDWORD $0 HKCU "${APPKEY}" "SetClassicMenu"
  ${If} $0 == 1
    DeleteRegKey HKCU "${CLASSICMENU}"
  ${EndIf}

  ; Explicit names only: never a recursive delete of $INSTDIR itself.
  RMDir /r "$INSTDIR\magick"
  Delete "$INSTDIR\ToPNG.exe"
  Delete "$INSTDIR\THIRD-PARTY.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$LOCALAPPDATA\ToPNG\ToPNG.log"
  Delete "$LOCALAPPDATA\ToPNG\ToPNG.old.log"
  Delete "$LOCALAPPDATA\ToPNG\errors.log"
  RMDir "$LOCALAPPDATA\ToPNG"

  DeleteRegKey HKCU "${UNINSTKEY}"
  DeleteRegKey HKCU "${APPKEY}"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
  ${If} $0 == 1
    !insertmacro RestartExplorer
  ${EndIf}
SectionEnd
