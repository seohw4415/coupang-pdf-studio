"""Build a self-contained Windows bundle from pinned dependencies."""
import os,sys,shutil,subprocess,urllib.request,zipfile,json
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
bundle=repo/'work/CoupangPDF';runtime=bundle/'runtime';app=bundle/'app'
runtime.mkdir(parents=True,exist_ok=True)
shutil.copytree(repo/'app',app,dirs_exist_ok=True)
shutil.copytree(repo/'source',repo/'work/source',dirs_exist_ok=True)
(repo/'output').mkdir(exist_ok=True)
url='https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip'
archive=repo/'work/python.zip';urllib.request.urlretrieve(url,archive)
with zipfile.ZipFile(archive) as z:z.extractall(runtime)
(runtime/'python312._pth').write_text('python312.zip\n.\nLib/site-packages\n../app\nimport site\n',encoding='utf-8')
subprocess.run([sys.executable,'-m','pip','install','--disable-pip-version-check','--no-compile','--target',str(runtime/'Lib/site-packages'),'PySide6-Essentials==6.8.3','shiboken6==6.8.3','PyMuPDF==1.26.6','PyPDF2==3.0.1','openpyxl==3.1.5'],check=True)
# Redistributable Microsoft runtime DLLs from the official Windows build runner.
for name in ['msvcp140.dll','msvcp140_1.dll','msvcp140_2.dll','vcruntime140.dll','vcruntime140_1.dll']:
    f=Path(os.environ['WINDIR'])/'System32'/name
    if not f.is_file():raise RuntimeError('Missing Microsoft runtime: '+name)
    shutil.copy2(f,runtime/name)
(runtime/'Microsoft_runtime_notice.txt').write_text('Microsoft Visual C++ runtime redistributable DLLs. Copyright Microsoft Corporation. Distributed with this application under the Microsoft Visual Studio redistributable terms.\n')
version=json.loads((app/'version.json').read_text())['version']
rc=(app/'launcher.rc').read_text().replace('../CoupangPDF/app/app.ico','app.ico').replace('2,0,0,0',version.replace('.',',')+',0').replace('2.0.0',version)
(app/'launcher.rc').write_text(rc)
subprocess.run(['rc','/nologo','/fo','launcher.res','launcher.rc'],cwd=app,check=True)
subprocess.run(['cl','/nologo','/O2','launcher.c','launcher.res','/Fe:'+str(bundle/'CoupangPDF.exe'),'user32.lib','/link','/SUBSYSTEM:WINDOWS'],cwd=app,check=True)
for name in ('launcher.obj','launcher.res'):(app/name).unlink(missing_ok=True)
for d in bundle.rglob('__pycache__'):shutil.rmtree(d)
shutil.copy2(repo/'README.md',bundle/'사용방법.txt')
shutil.copytree(repo/'source',bundle/'source',dirs_exist_ok=True)
subprocess.run([sys.executable,str(repo/'work/source/package_release.py')],check=True)
nsis=Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))/'NSIS/makensis.exe'
subprocess.run([str(nsis),'/INPUTCHARSET','UTF8','/V2','installer.nsi'],cwd=repo/'work/source',check=True)
with zipfile.ZipFile(repo/f'output/CoupangPDF_Source_{version}.zip','w',zipfile.ZIP_DEFLATED) as z:
    for folder in ['app','source','tests','.github']:
        for p in (repo/folder).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:z.write(p,p.relative_to(repo))
    z.write(repo/'README.md','README.md')
