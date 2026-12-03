"""Install, start the real Qt GUI, and switch a verified staged version on Windows."""
import ctypes,json,os,shutil,subprocess,sys,tempfile,time,zipfile,io,hashlib
from pathlib import Path
from unittest.mock import patch
repo=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo/'app'))
import update_core as u
root=Path(tempfile.gettempdir())/'CPDF_Smoke_한글'
if root.exists():shutil.rmtree(root)
installer=repo/f'output/CoupangPDF_Setup_{u.VERSION}.exe'
from verify_shell_windows import seed_legacy,verify_shell
seed_legacy(root,installer)
subprocess.run([str(installer),'/S','/D='+str(root)],check=True,timeout=120)
assert (root/'CoupangPDF.exe').is_file(),list(root.iterdir())
error_log=root/'shell-repair-error.log'
if error_log.exists():print(error_log.read_text(encoding='utf-8'),flush=True)
assert (root/('shell-repair-'+u.VERSION+'.json')).exists(), 'Shortcut repair did not complete'
verify_shell(root,installer)

def wait_until(fn,seconds=50):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if fn():return
        time.sleep(.1)
    raise AssertionError('Timed out waiting for GUI or update state')

def stop_gui():
    user=ctypes.windll.user32
    user.GetWindowTextW.argtypes=[ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_int]
    user.PostMessageW.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_size_t,ctypes.c_ssize_t]
    # Qt's main window and message dialogs, confined to this isolated CI test.
    def visit(hwnd,_):
        buf=ctypes.create_unicode_buffer(512);user.GetWindowTextW(hwnd,buf,512)
        if buf.value=='쿠팡 PDF 통합 도우미':user.PostMessageW(hwnd,0x0010,0,0)
        return True
    cb=ctypes.WINFUNCTYPE(ctypes.c_bool,ctypes.c_void_p,ctypes.c_void_p)(visit)
    user.EnumWindows(cb,0)

p=subprocess.Popen([str(root/'runtime/pythonw.exe'),str(root/'app/desktop.py')])
try:
    wait_until(lambda:any(root.glob('.ready-*')))
    stop_gui();p.wait(timeout=40)
    assert p.returncode==0
finally:
    if p.poll() is None:p.kill()
print('WINDOWS_INSTALL_AND_QT_START_PASS')

# Exercise the same archive transfer, hash check and staging implementation with
# a local deterministic transport, then run the real supervisor and updated GUI.
next_parts=list(u.version(u.VERSION));next_parts[-1]+=1
next_version='.'.join(map(str,next_parts))
raw=io.BytesIO()
with zipfile.ZipFile(repo/f'output/CoupangPDF_Update_{u.VERSION}.zip') as source,zipfile.ZipFile(raw,'w',zipfile.ZIP_DEFLATED) as dest:
    for item in source.infolist():
        data=source.read(item)
        if item.filename=='app/version.json':data=json.dumps({'version':next_version}).encode()
        if item.filename=='app/update_core.py':data=data.replace(('VERSION = '+repr(u.VERSION)).encode(),('VERSION = '+repr(next_version)).encode())
        dest.writestr(item,data)
payload=raw.getvalue()
data=dict(app='CoupangPDFStudio',format=1,version=next_version,url=f'https://github.com/{u.REPO}/releases/download/v{next_version}/CoupangPDF_Update_{next_version}.zip',sha256=hashlib.sha256(payload).hexdigest(),size=len(payload))
with patch.object(u,'open_url',return_value=io.BytesIO(payload)):
    staged=u.stage(data,root)
u.atomic_json(root/'update-state.json',{'current':'base','pending':staged})
p=subprocess.Popen([str(root/'runtime/pythonw.exe'),str(root/'app/desktop.py')])
try:
    wait_until(lambda:u.read_json(root/'update-state.json',{}).get('current')==next_version)
    stop_gui();p.wait(timeout=40)
    assert p.returncode==0
    state=u.read_json(root/'update-state.json',{})
    assert state['previous']=='base' and 'pending' not in state,state
finally:
    if p.poll() is None:p.kill()
print('WINDOWS_VERIFIED_UPDATE_AND_RESTART_PASS')

# Reinstall must use the newly installed base, not a previously selected bundle.
subprocess.run([str(installer),'/S','/D='+str(root)],check=True,timeout=120)
assert not (root/'update-state.json').exists(), 'Reinstall kept the old active bundle'
assert (root/'versions'/next_version).is_dir(), 'Existing update bundles should be preserved'
p=subprocess.Popen([str(root/'runtime/pythonw.exe'),str(root/'app/desktop.py')])
try:
    wait_until(lambda:any(root.glob('.ready-*')))
    stop_gui();p.wait(timeout=40)
    assert p.returncode==0
finally:
    if p.poll() is None:p.kill()
print('WINDOWS_REINSTALL_BASE_RESTART_PASS')
