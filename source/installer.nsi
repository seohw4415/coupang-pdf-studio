Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
Name "쿠팡 PDF 통합 도우미"
OutFile "..\..\output\CoupangPDF_Setup_2.4.0.exe"
InstallDir "$LOCALAPPDATA\Programs\CoupangPDFStudio"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 32
BrandingText "쿠팡 PDF 통합 도우미 2.4.0"
VIProductVersion "2.4.0.0"
VIAddVersionKey /LANG=1042 "ProductName" "쿠팡 PDF 통합 도우미"
VIAddVersionKey /LANG=1042 "FileDescription" "쿠팡 PDF 통합 도우미 설치 프로그램"
VIAddVersionKey /LANG=1042 "FileVersion" "2.4.0"
VIAddVersionKey /LANG=1042 "LegalCopyright" "Coupang PDF Studio"
!define MUI_ICON "..\CoupangPDF\app\app.ico"
!define MUI_UNICON "..\CoupangPDF\app\app.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "쿠팡 PDF 통합 도우미 설치"
!define MUI_WELCOMEPAGE_TEXT "라벨·명세서 PDF와 납품정보 엑셀을 한 번에 정리합니다.$\r$\n$\r$\n이 설치 프로그램은 현재 사용자 계정에 프로그램과 바탕화면 바로가기를 설치합니다.$\r$\n$\r$\n이전 버전이 실행 중이면 먼저 종료해 주세요."
!define MUI_FINISHPAGE_RUN "$INSTDIR\CoupangPDF.exe"
!define MUI_FINISHPAGE_RUN_TEXT "쿠팡 PDF 통합 도우미 실행"
!define MUI_FINISHPAGE_TEXT "설치가 완료되었습니다.$\r$\n$\r$\n다음부터는 바탕화면의 '쿠팡 PDF 통합 도우미' 아이콘을 실행해 주세요."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Korean"
Function .onInit
 ${IfNot} ${RunningX64}
  MessageBox MB_ICONSTOP "Windows 10/11 64비트가 필요합니다."
  Abort
 ${EndIf}
 ${IfNot} ${AtLeastWin10}
  MessageBox MB_ICONSTOP "Windows 10 이상이 필요합니다."
  Abort
 ${EndIf}
 SetShellVarContext current
FunctionEnd
Section "Install"
 SetShellVarContext current
 SetOutPath "$INSTDIR"
 SetOverwrite on
 File /r "..\CoupangPDF\*"
 ; Launch this installed bundle instead of an older in-app update.
 Delete "$INSTDIR\update-state.json"
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 ExecWait '"$INSTDIR\runtime\pythonw.exe" "$INSTDIR\app\shell_repair.py" "$INSTDIR"' $0
 ${If} $0 != 0
  MessageBox MB_ICONEXCLAMATION "이전 바로가기 정리를 완료하지 못했습니다. 프로그램을 실행하면 다시 시도합니다." /SD IDOK
 ${EndIf}
 CreateDirectory "$SMPROGRAMS\쿠팡 PDF 통합 도우미"
 CreateShortCut "$DESKTOP\쿠팡 PDF 통합 도우미.lnk" "$INSTDIR\CoupangPDF.exe" "" "$INSTDIR\CoupangPDF.exe" 0
 CreateShortCut "$SMPROGRAMS\쿠팡 PDF 통합 도우미\쿠팡 PDF 통합 도우미.lnk" "$INSTDIR\CoupangPDF.exe" "" "$INSTDIR\CoupangPDF.exe" 0
 CreateShortCut "$SMPROGRAMS\쿠팡 PDF 통합 도우미\제거.lnk" "$INSTDIR\Uninstall.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio" "DisplayName" "쿠팡 PDF 통합 도우미"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio" "DisplayVersion" "2.4.0"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio" "DisplayIcon" "$INSTDIR\CoupangPDF.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio" "InstallLocation" "$INSTDIR"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio" "NoModify" 1
 WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio" "NoRepair" 1
SectionEnd
Section "Uninstall"
 SetShellVarContext current
 Delete "$DESKTOP\쿠팡 PDF 통합 도우미.lnk"
 Delete "$SMPROGRAMS\쿠팡 PDF 통합 도우미\쿠팡 PDF 통합 도우미.lnk"
 Delete "$SMPROGRAMS\쿠팡 PDF 통합 도우미\제거.lnk"
 RMDir "$SMPROGRAMS\쿠팡 PDF 통합 도우미"
 Delete "$INSTDIR\CoupangPDF.exe"
 Delete "$INSTDIR\사용방법.txt"
 Delete "$INSTDIR\검증결과.txt"
 RMDir /r "$INSTDIR\app"
 RMDir /r "$INSTDIR\runtime"
 RMDir /r "$INSTDIR\source"
 RMDir /r "$INSTDIR\versions"
 Delete "$INSTDIR\update-state.json"
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
 DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio"
SectionEnd
