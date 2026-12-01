"""Repair only this app's known 2.1.0 shortcuts; preserve all unrelated files."""
import base64,json,os,subprocess,sys
from pathlib import Path
from update_core import VERSION
NAME='쿠팡 PDF 통합 도우미'
def legacy_names(text):
    raw=text.encode('utf-8')
    win1252=''.join(bytes([b]).decode('cp1252') if b not in (0x81,0x8d,0x8f,0x90,0x9d) else chr(b) for b in raw)
    return sorted({win1252,raw.decode('cp1252',errors='replace'),raw.decode('latin1')})
def repair(root):
    if os.name!='nt':return
    root=Path(root).resolve()
    marker=root/('shell-repair-'+VERSION+'.json')
    if marker.exists():return
    data={'root':str(root),'name':NAME,'version':VERSION,'oldNames':legacy_names(NAME),'oldRemoveNames':legacy_names('제거')}
    encoded=base64.b64encode(json.dumps(data,ensure_ascii=False).encode('utf-8')).decode()
    script=r'''
$ErrorActionPreference='Stop'
$d=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('PAYLOAD'))|ConvertFrom-Json
$shell=New-Object -ComObject WScript.Shell
$desktop=[Environment]::GetFolderPath('Desktop')
$programs=[Environment]::GetFolderPath('Programs')
$exe=[string](Join-Path $d.root 'CoupangPDF.exe')
$uninstall=[string](Join-Path $d.root 'Uninstall.exe')
function Remove-OwnedLink($path) {
 if(Test-Path -LiteralPath $path -PathType Leaf) {
  $link=$shell.CreateShortcut($path)
  if($link.TargetPath -ieq $exe -or $link.TargetPath -ieq $uninstall) {Remove-Item -LiteralPath $path}
 }
}
foreach($old in $d.oldNames) {
 Remove-OwnedLink (Join-Path $desktop ($old+'.lnk'))
 $dir=Join-Path $programs $old
 Remove-OwnedLink (Join-Path $dir ($old+'.lnk'))
 foreach($removeName in $d.oldRemoveNames) {Remove-OwnedLink (Join-Path $dir ($removeName+'.lnk'))}
 if((Test-Path -LiteralPath $dir -PathType Container) -and @(Get-ChildItem -LiteralPath $dir -Force).Count -eq 0) {
  [IO.Directory]::Delete($dir)
 }
}
$correct=Join-Path $programs $d.name
[IO.Directory]::CreateDirectory($correct)|Out-Null
foreach($path in @((Join-Path $desktop ($d.name+'.lnk')),(Join-Path $correct ($d.name+'.lnk')))) {
 $link=$shell.CreateShortcut($path);$link.TargetPath=$exe;$link.WorkingDirectory=[string]$d.root;$link.IconLocation=$exe+',0';$link.Save()
}
$link=$shell.CreateShortcut((Join-Path $correct '제거.lnk'));$link.TargetPath=$uninstall;$link.Save()
$key='HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio'
if((Test-Path $key) -and (Get-ItemProperty $key).InstallLocation -ieq $d.root) {
 Set-ItemProperty $key DisplayName $d.name
 Set-ItemProperty $key DisplayVersion $d.version
}
'''.replace('PAYLOAD',encoded)
    powershell=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
    result=subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(script.encode('utf-16le')).decode()],capture_output=True,timeout=45,creationflags=0x08000000)
    if result.returncode:
        (root/'shell-repair-error.log').write_bytes(result.stdout+result.stderr)
        raise RuntimeError('Shortcut repair failed')
    marker.write_text(json.dumps({'version':VERSION,'status':'ok'}),encoding='utf-8')
if __name__=='__main__':repair(sys.argv[1])
