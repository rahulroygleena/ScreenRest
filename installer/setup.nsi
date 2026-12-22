Target amd64-unicode
Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
Name "ScreenRest 2.0.1"
OutFile "..\out\ScreenRest_2.0.1_Setup_x64.exe"
InstallDir "$LOCALAPPDATA\Programs\ScreenRest"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 16
CRCCheck force
ManifestDPIAware true
VIProductVersion "2.0.1.0"
VIAddVersionKey "ProductName" "ScreenRest"
VIAddVersionKey "FileDescription" "ScreenRest offline installer"
VIAddVersionKey "FileVersion" "2.0.1"
VIAddVersionKey "LegalCopyright" "Copyright (c) 2026 Rahul Roy"
!define MUI_ICON "..\assets\ScreenRest.ico"
!define MUI_UNICON "..\assets\ScreenRest.ico"
!define MUI_WELCOMEPAGE_TEXT "Install ScreenRest for your Windows account. The app includes its own Python and Qt runtime. No internet connection is needed.$\r$\n$\r$\nQuit earlier copies from the system tray before continuing. Setup will test the installed files with temporary data."
!define MUI_FINISHPAGE_RUN "$INSTDIR\ScreenRest.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open ScreenRest"
!define MUI_FINISHPAGE_TEXT "Installation and the automatic app check passed. The test report is available from the ScreenRest folder in the Start menu.$\r$\n$\r$\nYou can enable automatic startup in Preferences."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ScreenRest"
Section
  SetShellVarContext current
  SetRegView 64
  SetOutPath "$INSTDIR"
  SetOverwrite on
  File /r "..\out\payload\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "ScreenRest"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "2.0.1"
  WriteRegStr HKCU "${KEY}" "Publisher" "Rahul Roy"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\ScreenRest.exe"
  WriteRegStr HKCU "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  CreateDirectory "$SMPROGRAMS\ScreenRest"
  CreateShortcut "$SMPROGRAMS\ScreenRest\ScreenRest.lnk" "$INSTDIR\ScreenRest.exe"
  CreateShortcut "$SMPROGRAMS\ScreenRest\Installation check.lnk" "$INSTDIR\InstallTest.txt"
  CreateShortcut "$SMPROGRAMS\ScreenRest\Uninstall ScreenRest.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\ScreenRest.lnk" "$INSTDIR\ScreenRest.exe"
  DetailPrint "Checking the installed Windows runtime and reminder controls..."
  Delete "$INSTDIR\InstallTest.txt"
  ClearErrors
  ExecWait '"$INSTDIR\pythonw.exe" -B "$INSTDIR\check.py"' $0
  IfErrors failed
  StrCmp $0 0 0 failed
  IfFileExists "$INSTDIR\InstallTest.txt" done failed
  failed:
    MessageBox MB_ICONSTOP "The app check failed. See InstallTest.txt in $INSTDIR if available. You can remove this installation from Windows Settings." /SD IDOK
    SetErrorLevel 2
    Abort
  done:
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  SetRegView 64
  ReadRegStr $0 HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "ScreenRest"
  StrCmp $0 '"$INSTDIR\pythonw.exe" "$INSTDIR\screenrest.py" --tray' removeStartup
  StrCmp $0 '$INSTDIR\pythonw.exe $INSTDIR\screenrest.py --tray' removeStartup keepStartup
  removeStartup:
    DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "ScreenRest"
  keepStartup:
  Delete "$SMPROGRAMS\ScreenRest\ScreenRest.lnk"
  Delete "$SMPROGRAMS\ScreenRest\Installation check.lnk"
  Delete "$SMPROGRAMS\ScreenRest\Uninstall ScreenRest.lnk"
  RMDir "$SMPROGRAMS\ScreenRest"
  Delete "$DESKTOP\ScreenRest.lnk"
  !include "..\out\remove.nsh"
  Delete "$INSTDIR\InstallTest.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${KEY}"
SectionEnd
