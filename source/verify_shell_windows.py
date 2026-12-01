"""Regression: assert literal Korean names, legacy cleanup, and unrelated preservation."""
import base64,json,os,subprocess
from pathlib import Path
from shell_repair import NAME,legacy_names
from update_core import VERSION

def ps(code,data):
    payload=base64.b64encode(json.dumps(data,ensure_ascii=False).encode()).decode()
    script="$ErrorActionPreference='Stop';$d=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('"+payload+"'))|ConvertFrom-Json\n"+code
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(script.encode('utf-16le')).decode()],check=True,timeout=45)

def inputs(root,installer):
    return dict(root=str(root),installer=str(installer),name=NAME,old=legacy_names(NAME)[0],remove=legacy_names('제거')[0],version=VERSION)

def seed_legacy(root,installer):
    root.mkdir(parents=True,exist_ok=True)
    ps(r'''
$shell=New-Object -ComObject WScript.Shell
$desktop=[Environment]::GetFolderPath('Desktop');$programs=[Environment]::GetFolderPath('Programs')
$old=Join-Path $programs $d.old
[IO.Directory]::CreateDirectory($old)|Out-Null
foreach($path in @((Join-Path $old ($d.old+'.lnk')),(Join-Path $desktop ($d.old+'.lnk')))) {
 $l=$shell.CreateShortcut($path);$l.TargetPath=[string](Join-Path $d.root 'CoupangPDF.exe');$l.Save()
}
$l=$shell.CreateShortcut((Join-Path $old ($d.remove+'.lnk')));$l.TargetPath=[string](Join-Path $d.root 'Uninstall.exe');$l.Save()
[IO.File]::WriteAllText((Join-Path $old 'unrelated-test.txt'),'preserve me')
# This link shares the old uninstall filename but targets a different program.
$other=Join-Path $desktop ($d.remove+'.lnk')
$l=$shell.CreateShortcut($other);$l.TargetPath=[string](Join-Path $env:WINDIR 'notepad.exe');$l.Save()
''',inputs(root,installer))

def verify_shell(root,installer):
    ps(r'''
if((Get-Item -LiteralPath $d.installer).VersionInfo.ProductName -cne $d.name) {throw 'Installer ProductName is mojibake'}
$desktop=[Environment]::GetFolderPath('Desktop');$programs=[Environment]::GetFolderPath('Programs')
$correct=Join-Path $programs $d.name
foreach($p in @((Join-Path $correct ($d.name+'.lnk')),(Join-Path $correct '제거.lnk'),(Join-Path $desktop ($d.name+'.lnk')))) {
 if(!(Test-Path -LiteralPath $p)) {throw ('Missing exact Korean shortcut '+$p)}
}
$key=Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio'
if($key.DisplayName -cne $d.name -or $key.DisplayVersion -ne $d.version) {throw 'Registry Korean name/version mismatch'}
$old=Join-Path $programs $d.old
foreach($p in @((Join-Path $old ($d.old+'.lnk')),(Join-Path $old ($d.remove+'.lnk')),(Join-Path $desktop ($d.old+'.lnk')))) {
 if(Test-Path -LiteralPath $p) {throw ('Legacy owned shortcut remains '+$p)}
}
if(!(Test-Path -LiteralPath (Join-Path $old 'unrelated-test.txt'))) {throw 'Unrelated file removed'}
if(!(Test-Path -LiteralPath (Join-Path $desktop ($d.remove+'.lnk')))) {throw 'Unrelated shortcut removed'}
''',inputs(root,installer))
    print('WINDOWS_KOREAN_INSTALLER_SHORTCUT_REGISTRY_AND_LEGACY_CLEANUP_PASS')
