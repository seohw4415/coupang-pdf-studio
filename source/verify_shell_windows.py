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
    from shell_repair import shortcut,shell_folder
    root.mkdir(parents=True,exist_ok=True)
    desktop=shell_folder(0x10);programs=shell_folder(2)
    old=programs/legacy_names(NAME)[0]
    for path in (old/(old.name+'.lnk'),desktop/(old.name+'.lnk')):
        shortcut(path,root/'CoupangPDF.exe')
    shortcut(old/(legacy_names('제거')[0]+'.lnk'),root/'Uninstall.exe')
    (old/'unrelated-test.txt').write_text('preserve me')
    shortcut(desktop/(legacy_names('제거')[0]+'.lnk'),Path(os.environ['WINDIR'])/'notepad.exe')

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
