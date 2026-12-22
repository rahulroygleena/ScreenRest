Target amd64-unicode
Unicode true
Name "ScreenRest"
Icon "..\assets\ScreenRest.ico"
OutFile "..\out\payload\ScreenRest.exe"
SilentInstall silent
RequestExecutionLevel user
SetCompress off
VIProductVersion "2.0.1.0"
VIAddVersionKey "ProductName" "ScreenRest"
VIAddVersionKey "FileDescription" "ScreenRest break reminders"
VIAddVersionKey "FileVersion" "2.0.1"
VIAddVersionKey "LegalCopyright" "Copyright (c) 2026 Rahul Roy"
Section
  SetOutPath "$EXEDIR"
  Exec '"$EXEDIR\pythonw.exe" -B "$EXEDIR\screenrest.py"'
  IfErrors 0 done
    MessageBox MB_ICONSTOP "ScreenRest could not launch. Reinstall ScreenRest to restore its runtime."
    SetErrorLevel 1
  done:
SectionEnd
