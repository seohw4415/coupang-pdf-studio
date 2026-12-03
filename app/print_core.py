"""A4 2x2 layout and ordered, single-job printing via the existing SumatraPDF."""
from pathlib import Path
import json,os,re,subprocess,tempfile,uuid
import fitz
from contextlib import nullcontext

def name_key(path):
    return [int(x) if x.isdigit() else x.casefold() for x in re.split(r'(\d+)',Path(path).name)]

def find_sumatra():
    for base in (os.environ.get('LOCALAPPDATA'),os.environ.get('ProgramFiles'),os.environ.get('ProgramFiles(x86)')):
        if base:
            p=Path(base)/'SumatraPDF/SumatraPDF.exe'
            if p.is_file():return str(p)
    return ''

def count_2x2_sheets(files):
    """Count each file separately, matching make_2x2's fresh-sheet boundary."""
    total=0
    for path in files:
        with fitz.open(path) as source:
            if source.needs_pass or not len(source):
                raise ValueError('읽을 수 없는 PDF: '+Path(path).name)
            total+=(len(source)+3)//4
    return total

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

def print_batch(items,folder,sumatra,printer,progress=None,runner=None,spool_path=None):
    """Success is Sumatra exit 0, not confirmation of physical paper output."""
    runner=runner or subprocess.run
    exe=Path(sumatra)
    if not exe.is_file():raise ValueError('SumatraPDF.exe 위치를 확인해 주세요.')
    if not printer:raise ValueError('기본 프린터가 없습니다. Windows에서 기본 프린터를 설정해 주세요.')
    items=sorted(items,key=lambda i:name_key(i['path']))
    if not items:raise ValueError('출력할 PDF가 없습니다.')
    journal=Path(folder)/('출력기록_'+uuid.uuid4().hex[:10]+'.json')
    report={'state':'준비','printer':printer,'order':[Path(i['path']).name for i in items]}
    def save():
        temp=journal.with_suffix('.tmp');temp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(temp,journal)
    save()
    try:
        with (nullcontext(None) if spool_path else tempfile.TemporaryDirectory(prefix='coupang_print_')) as work:
            merged=Path(spool_path) if spool_path else Path(work)/'2x2_print.pdf'
            if merged.exists():merged.unlink()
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
    return report
