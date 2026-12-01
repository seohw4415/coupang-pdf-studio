"""Stable supervisor: keep this bootstrap compatible with the initial runtime."""
import ctypes, hashlib, json, os, subprocess, sys, time, uuid
from pathlib import Path
from update_core import atomic_json, read_json, version
ROOT=Path(__file__).resolve().parent.parent
STATE=ROOT/'update-state.json'

def run_child(bundle,trial=False):
    token=ROOT/('.ready-'+uuid.uuid4().hex)
    env=os.environ.copy();env['COUPANG_INSTALL_ROOT']=str(ROOT);env['COUPANG_READY_FILE']=str(token)
    python=bundle/'runtime/pythonw.exe' if os.name=='nt' else Path(sys.executable)
    p=subprocess.Popen([str(python),str(bundle/'app/main.py')],cwd=str(bundle),env=env)
    ready=False
    try:
        deadline=time.monotonic()+45
        while time.monotonic()<deadline:
            if token.exists():ready=True;break
            if p.poll() is not None:break
            time.sleep(.1)
        if not ready:
            if p.poll() is None:p.terminate();p.wait(timeout=10)
            return False,1
        if trial:
            s=read_json(STATE,{})
            s['previous']=s.get('current','base');s['current']=bundle.name;s.pop('pending',None)
            atomic_json(STATE,s)
        return True,p.wait()
    finally:token.unlink(missing_ok=True)

def resolve(v):
    if v=='base':return ROOT
    version(v)
    return ROOT/'versions'/v

def notify(message):
    if os.name=='nt':ctypes.windll.user32.MessageBoxW(None,message,'쿠팡 PDF 통합 도우미',0x30)

def main():
    mutex=None
    if os.name=='nt':
        kernel=ctypes.windll.kernel32;kernel.CreateMutexW.restype=ctypes.c_void_p
        mutex=kernel.CreateMutexW(None,False,'Local\\CoupangPDFStudio-'+hashlib.sha256(str(ROOT).lower().encode()).hexdigest()[:24])
        if kernel.GetLastError()==183:
            notify('프로그램이 이미 실행 중입니다. 기존 창을 확인해 주세요.');return
    try:
        while True:
            s=read_json(STATE,{});current=s.get('current','base');pending=s.pop('pending',None)
            if pending:
                # Clear before trial: power loss can always reopen the old version.
                atomic_json(STATE,s)
                try:ok,code=run_child(resolve(pending),True)
                except Exception:ok,code=False,1
                if not ok:
                    s['failed']=pending;atomic_json(STATE,s)
                    notify('새 버전을 시작하지 못해 이전 버전으로 돌아갑니다. 기존 PDF와 엑셀은 유지됩니다.')
                    continue
            else:
                try:ok,code=run_child(resolve(current))
                except Exception:ok,code=False,1
                if not ok:
                    if current!='base':
                        s['current']='base';s['failed']=current;atomic_json(STATE,s)
                        notify('프로그램을 시작하지 못해 기본 설치 버전으로 복구합니다.');continue
                    notify('프로그램 시작에 실패했습니다. 설치파일을 다시 실행해 주세요.');return
            if code!=75:return
    finally:
        if mutex:
            ctypes.windll.kernel32.CloseHandle.argtypes=[ctypes.c_void_p]
            ctypes.windll.kernel32.CloseHandle(mutex)

if __name__=='__main__':main()
