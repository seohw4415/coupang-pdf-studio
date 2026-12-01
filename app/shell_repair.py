"""Unicode Windows shortcuts; remove only known links targeting this installation."""
import ctypes,json,os,sys,uuid
from pathlib import Path
from update_core import VERSION
NAME='쿠팡 PDF 통합 도우미'
def legacy_names(text):
    raw=text.encode('utf-8')
    win1252=''.join(bytes([b]).decode('cp1252') if b not in (0x81,0x8d,0x8f,0x90,0x9d) else chr(b) for b in raw)
    return sorted({win1252,raw.decode('cp1252',errors='replace'),raw.decode('latin1')})
def shell_folder(csidl):
    buf=ctypes.create_unicode_buffer(32768)
    if ctypes.windll.shell32.SHGetFolderPathW(None,csidl,None,0,buf):raise OSError('Shell folder unavailable')
    return Path(buf.value)
def shortcut(path,target=None):
    """Use IShellLinkW/IPersistFile, avoiding WScript's ANSI target validation."""
    from ctypes import wintypes as w
    ole=ctypes.OleDLL('ole32')
    ole.CoInitialize(None)
    obj=ctypes.c_void_p();persist=ctypes.c_void_p()
    def guid(s):return (ctypes.c_ubyte*16).from_buffer_copy(uuid.UUID(s).bytes_le)
    def call(ptr,index,types,*args):
        table=ctypes.cast(ptr,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long,ctypes.c_void_p,*types)(table[index])(ptr,*args)
    def check(hr):
        if hr<0:raise OSError('Windows shortcut HRESULT '+hex(hr&0xffffffff))
    try:
        check(ole.CoCreateInstance(ctypes.byref(guid('00021401-0000-0000-c000-000000000046')),None,1,ctypes.byref(guid('000214f9-0000-0000-c000-000000000046')),ctypes.byref(obj)))
        check(call(obj,0,[ctypes.c_void_p,ctypes.c_void_p],ctypes.byref(guid('0000010b-0000-0000-c000-000000000046')),ctypes.byref(persist)))
        if target is None:
            check(call(persist,5,[w.LPCWSTR,w.DWORD],str(path),0))
            buf=ctypes.create_unicode_buffer(32768)
            check(call(obj,3,[w.LPWSTR,ctypes.c_int,ctypes.c_void_p,w.DWORD],buf,len(buf),None,4))
            return buf.value
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        check(call(obj,20,[w.LPCWSTR],str(target)))
        check(call(obj,9,[w.LPCWSTR],str(Path(target).parent)))
        check(call(persist,6,[w.LPCWSTR,w.BOOL],str(path),True))
    finally:
        if persist.value:call(persist,2,[])
        if obj.value:call(obj,2,[])
        ole.CoUninitialize()
def repair(root):
    if os.name!='nt':return
    import winreg
    root=Path(root).resolve();marker=root/('shell-repair-'+VERSION+'.json')
    if marker.exists():return
    desktop=shell_folder(0x10);programs=shell_folder(2)
    exe=root/'CoupangPDF.exe';uninstall=root/'Uninstall.exe'
    targets=(exe,uninstall)
    def remove_owned(path):
        if not path.is_file():return
        target=shortcut(path)
        if not target:return
        for owned in targets:
            try:
                if os.path.samefile(target,owned):
                    path.unlink();return
            except (FileNotFoundError,OSError):pass
    for old in legacy_names(NAME):
        remove_owned(desktop/(old+'.lnk'))
        directory=programs/old
        remove_owned(directory/(old+'.lnk'))
        for name in legacy_names('제거'):remove_owned(directory/(name+'.lnk'))
        if directory.is_dir() and not any(directory.iterdir()):directory.rmdir()
    correct=programs/NAME
    for path in (desktop/(NAME+'.lnk'),correct/(NAME+'.lnk')):shortcut(path,exe)
    shortcut(correct/'제거.lnk',uninstall)
    keypath=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\CoupangPDFStudio'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,keypath,0,winreg.KEY_READ|winreg.KEY_WRITE) as key:
            location=winreg.QueryValueEx(key,'InstallLocation')[0]
            if os.path.normcase(location)==os.path.normcase(str(root)):
                winreg.SetValueEx(key,'DisplayName',0,winreg.REG_SZ,NAME)
                winreg.SetValueEx(key,'DisplayVersion',0,winreg.REG_SZ,VERSION)
    except FileNotFoundError:pass
    marker.write_text(json.dumps({'version':VERSION,'status':'ok'}),encoding='utf-8')
if __name__=='__main__':
    try:repair(sys.argv[1])
    except Exception:
        import traceback
        (Path(sys.argv[1])/'shell-repair-error.log').write_text(traceback.format_exc(),encoding='utf-8')
        raise
