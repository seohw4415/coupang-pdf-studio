"""A4 2x2 layout and ordered, single-job printing via the existing SumatraPDF."""
from pathlib import Path
import ctypes,hashlib,json,os,re,subprocess,tempfile,uuid
import fitz

def name_key(path):
    return [int(x) if x.isdigit() else x.casefold() for x in re.split(r'(\d+)',Path(path).name)]

def fingerprint(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def find_sumatra():
    for base in (os.environ.get('LOCALAPPDATA'),os.environ.get('ProgramFiles'),os.environ.get('ProgramFiles(x86)')):
        if base:
            p=Path(base)/'SumatraPDF/SumatraPDF.exe'
            if p.is_file():return str(p)
    return ''

def make_2x2(files,destination):
    """Match attached macro: A4 595x842, 12pt inset, TL/TR/BL/BR; fresh sheet per file."""
    ordered=sorted([Path(p) for p in files],key=name_key)
    if not ordered:raise ValueError('출력할 PDF가 없습니다.')
    with fitz.open() as out:
        for path in ordered:
            with fitz.open(path) as source:
                if source.needs_pass or not len(source):raise ValueError('읽을 수 없는 PDF: '+path.name)
                for i in range(len(source)):
                    if i%4==0:sheet=out.new_page(width=595,height=842)
                    col=i%2;row=(i%4)//2
                    rect=fitz.Rect(col*297.5+12,row*421+12,(col+1)*297.5-12,(row+1)*421-12)
                    # Empty pages still occupy their cell.
                    if source[i].get_contents():sheet.show_pdf_page(rect,source,i)
        out.save(destination,garbage=4,deflate=True)
        return len(out)

def recycle(path):
    """Never fall back to permanent deletion."""
    if os.name!='nt':raise RuntimeError('휴지통 이동은 Windows에서 사용할 수 있습니다.')
    from ctypes import wintypes as w
    absolute=Path(path).resolve()
    if ctypes.windll.kernel32.GetDriveTypeW(str(absolute.anchor))!=3:
        raise RuntimeError('공유폴더·이동식 드라이브의 원본은 보존했습니다.')
    ole=ctypes.OleDLL('ole32');shell=ctypes.OleDLL('shell32')
    ole.CoInitialize(None);operation=ctypes.c_void_p();item=ctypes.c_void_p()
    def guid(value):return (ctypes.c_ubyte*16).from_buffer_copy(uuid.UUID(value).bytes_le)
    def call(ptr,index,types,*args):
        table=ctypes.cast(ptr,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        hr=ctypes.WINFUNCTYPE(ctypes.c_long,ctypes.c_void_p,*types)(table[index])(ptr,*args)
        if hr<0:raise OSError('휴지통 이동 실패: '+hex(hr&0xffffffff))
        return hr
    try:
        ole.CoCreateInstance(ctypes.byref(guid('3ad05575-8857-4850-9277-11b85bdb8e09')),None,1,ctypes.byref(guid('947aab5f-0a5c-4c13-b4d6-4bf7836fc9f8')),ctypes.byref(operation))
        # Windows 8+ forced recycle; errors stop the operation without fallback.
        call(operation,5,[w.DWORD],0x80000|0x100000|0x20000000|0x400|0x10|0x4)
        shell.SHCreateItemFromParsingName(w.LPCWSTR(str(absolute)),None,ctypes.byref(guid('43826d1e-e718-42ee-bc55-a1e261c37bfe')),ctypes.byref(item))
        call(operation,18,[ctypes.c_void_p,ctypes.c_void_p],item,None)
        call(operation,21,[])
        aborted=w.BOOL();call(operation,22,[ctypes.c_void_p],ctypes.byref(aborted))
        if aborted.value or absolute.exists():raise RuntimeError('휴지통 이동이 완료되지 않아 원본을 보존했습니다.')
    finally:
        if item.value:call(item,2,[])
        if operation.value:call(operation,2,[])
        ole.CoUninitialize()

def print_batch(items,folder,sumatra,printer,cleanup=False,progress=None,runner=None,recycler=None):
    """Success is Sumatra exit 0, not confirmation of physical paper output."""
    runner=runner or subprocess.run;recycler=recycler or recycle
    exe=Path(sumatra)
    if not exe.is_file():raise ValueError('SumatraPDF.exe 위치를 확인해 주세요.')
    if not printer:raise ValueError('기본 프린터가 없습니다. Windows에서 기본 프린터를 설정해 주세요.')
    items=sorted(items,key=lambda i:name_key(i['path']))
    if not items:raise ValueError('출력할 PDF가 없습니다.')
    journal=Path(folder)/('출력기록_'+uuid.uuid4().hex[:10]+'.json')
    report={'state':'준비','printer':printer,'order':[Path(i['path']).name for i in items],'cleanup':[]}
    def save():
        temp=journal.with_suffix('.tmp');temp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(temp,journal)
    save()
    try:
        with tempfile.TemporaryDirectory(prefix='coupang_print_') as work:
            merged=Path(work)/'2x2_print.pdf'
            if progress:progress('이름순으로 A4 2×2 출력물을 준비하고 있습니다…')
            report['sheets']=make_2x2([i['path'] for i in items],merged)
            report['state']='전송 중';save()
            if progress:progress(f"{len(items)}개 PDF · A4 {report['sheets']}장 인쇄 요청 중…")
            cmd=[str(exe),'-print-to',printer,'-silent','-print-settings','portrait,fit',str(merged)]
            result=runner(cmd,timeout=300,creationflags=0x08000000 if os.name=='nt' else 0)
            if result.returncode:raise RuntimeError(f'인쇄 명령 실패 (코드 {result.returncode}). 원본은 보존했습니다.')
        report['state']='전송 완료';save()
    except Exception as exc:
        report['state']='실패 또는 확인 필요';report['error']=str(exc);save()
        raise RuntimeError(str(exc)+'\n프린터 대기열을 확인한 뒤 재시도해 주세요. 일부 인쇄됐을 수 있습니다.') from exc
    if cleanup:
        seen=set()
        for item in items:
            raw=item.get('source');expected=item.get('sha256')
            if not raw or raw in seen:continue
            seen.add(raw);entry={'source':raw,'status':'보존'}
            try:
                if not expected or fingerprint(raw)!=expected:raise RuntimeError('추출 이후 원본이 변경되어 보존했습니다.')
                recycler(raw);entry['status']='휴지통 이동'
            except Exception as exc:entry['reason']=str(exc)
            report['cleanup'].append(entry);save()
    return report
