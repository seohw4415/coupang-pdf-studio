"""Integrate the v12 page rules without moving/deleting user input or old output."""
from pathlib import Path
from datetime import datetime
import os,subprocess,time
import fitz
from manifest_legacy import find_korean_font,process_one_pdf
PRINT_SETTINGS='paper=A4,fit,simplex,1x,ignore-pdf-print-settings'

def build_manifest(files,folder,font_path=None,progress=None):
    folder=Path(folder);outdir=folder/'명세서_출력';outdir.mkdir(exist_ok=True)
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S_%f');output=outdir/f'일괄출력_{stamp}.pdf';log=outdir/f'실행로그_{stamp}.txt'
    font_path=font_path or find_korean_font();lines=[];ok=[];failed=[];start=time.perf_counter()
    with fitz.open() as merged:
        for p in sorted(map(Path,files),key=lambda p:p.name.lower()):
            if progress:progress('명세서 정렬·채번: '+p.name)
            # Commit each document only after all pages and footers succeed.
            with fitz.open() as one:
                if process_one_pdf(p,one,font_path,lines):merged.insert_pdf(one,links=False,annots=True);ok.append(str(p))
                else:failed.append(str(p))
        lines.append(f'[시간] PDF 처리 {time.perf_counter()-start:.2f}초')
        if len(merged):
            start=time.perf_counter();merged.save(output,garbage=4,deflate=True,clean=True)
            lines.append(f'[시간] PDF 저장 {time.perf_counter()-start:.2f}초')
    log.write_text('\n'.join(lines),encoding='utf-8-sig')
    return {'output':str(output) if ok else None,'log':str(log),'ok':ok,'failed':failed}

def submit_manifest(output,engine,printer,runner=None,shell_print=None):
    if engine and Path(engine).is_file():
        if not printer:raise ValueError('Windows 기본 프린터를 설정해 주세요.')
        result=(runner or subprocess.run)([str(engine),'-print-to',printer,'-print-settings',PRINT_SETTINGS,str(Path(output).resolve())],capture_output=True,text=True,errors='replace',timeout=300,creationflags=0x08000000 if os.name=='nt' else 0)
        if result.returncode:raise RuntimeError(f'인쇄 엔진 오류 {result.returncode}: '+(result.stderr or result.stdout or '')[:500])
        return 'sent'
    # v12 compatibility: the system PDF app does not provide completion status.
    (shell_print or os.startfile)(str(Path(output).resolve()),'print')
    return 'uncertain'
