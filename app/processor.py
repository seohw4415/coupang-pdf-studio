from pathlib import Path
import re, shutil, tempfile, datetime, os, ctypes
import fitz
from print_core import fingerprint
from openpyxl import load_workbook
from legacy_delivery import extract_from_pdf, save_nice_xlsx

TRUCK = re.compile(r'([가-힣A-Za-z0-9]+(?:\([A-Za-z0-9]+\))?_TRUCK_\d{3})')
TRUCK_LINE = re.compile(r'트럭\s*명\s*([가-힣A-Za-z0-9()_]+_TRUCK_\d{3})')

def desktop():
    if os.name == 'nt':
        b = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, b) != 0:
            raise RuntimeError('Windows 바탕화면 경로를 찾을 수 없습니다.')
        return Path(b.value)
    return Path.home() / 'Desktop'

def classify(name):
    n = name.lower()
    label = 'truck' in n or 'label' in n
    manifest = 'booking' in n or 'document' in n
    if manifest: return '명세서'  # TRUCK이 함께 있어도 명세서 키워드 우선
    if label: return '라벨'
    raise ValueError('파일명에 Truck/Label 또는 booking/document가 없습니다.')

def inspect_pdf(path, kind):
    with fitz.open(path) as doc:
        if doc.needs_pass: raise ValueError('암호가 걸린 PDF입니다.')
        if not len(doc): raise ValueError('페이지가 없는 PDF입니다.')
        texts = [doc[i].get_text() for i in range(min(len(doc),5))]
        name = None
        for text in texts[:5 if kind == '명세서' else 4]:
            m = (TRUCK_LINE.search(text) if kind == '명세서' else None) or TRUCK.search(text)
            if m:
                name = m.group(1); break
        if not name: raise ValueError('PDF에서 트럭명을 찾지 못했습니다. 텍스트/OCR가 포함된 PDF가 필요합니다.')
        prefix = '(CPLB)' if any('CPLB' in s for s in texts[:3]) else ''
        if name.startswith('(CPLB)'): prefix = ''
        return f'{prefix}{name}({kind}).pdf'

def unique(folder, name):
    p = folder / name
    i = 1
    while p.exists():
        p = folder / f'{Path(name).stem}({i}).pdf'; i += 1
    return p

def process(files, output_root=None, progress=None):
    root = Path(output_root) if output_root else desktop()
    root.mkdir(parents=True, exist_ok=True)
    records, rows = [], []
    counts = {'라벨':0, '명세서':0}
    final = root / ('쿠팡_PDF_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    with tempfile.TemporaryDirectory(prefix='coupang_work_', dir=root) as tmp:
        stage = Path(tmp) / 'result'; stage.mkdir()
        for kind in counts: (stage / kind).mkdir()
        for file_index, (path, original_name) in enumerate(files):
            record = {'file':original_name, 'status':'실패', 'source':str(Path(path).resolve())}
            try:
                kind = classify(original_name)
                before=fingerprint(path)
                dest = unique(stage / kind, inspect_pdf(path, kind))
                shutil.copyfile(path, dest)
                if fingerprint(dest)!=before:raise ValueError('처리 중 원본이 변경되었습니다. 다시 추가해 주세요.')
                record['sha256']=before
                record.update(status='완료', output=f'{kind}/{dest.name}')
                counts[kind] += 1
                if kind == '명세서':
                    try:
                        _, center, address, time, pallets = extract_from_pdf(dest)
                        rows.append({'파일명':dest.name, '납품 센터':center, '납품 센터주소':address,
                                     '입고예약시간(HH:MM)':time, '총 팔레트 수':pallets})
                        if '미검출' in (center,address,time) or pallets is None:
                            record['status']='확인 필요'; record['message']='엑셀에 미검출/빈칸이 있습니다. PDF와 비교해 주세요.'
                    except Exception as exc:
                        rows.append({'파일명':dest.name, '납품 센터':'미검출', '납품 센터주소':'미검출',
                                     '입고예약시간(HH:MM)':'미검출', '총 팔레트 수':None})
                        record.update(status='확인 필요', message=f'납품정보 추출 실패: {exc}')
            except Exception as exc:
                record['message'] = str(exc)
            records.append(record)
            if progress: progress(file_index + 1, len(files), dict(record))
        if not sum(counts.values()):
            return {'folder':None,'counts':counts,'records':records,'excel':False}
        if rows:
            rows.sort(key=lambda row:row['파일명'])
            xlsx = stage / '쿠팡_납품정보.xlsx'
            save_nice_xlsx(rows, xlsx, final / '명세서')
            wb = load_workbook(xlsx); ws=wb.active
            for row in ws.iter_rows(min_row=2):
                row[0].hyperlink = '명세서/' + row[0].value
                for cell in row:
                    if isinstance(cell.value,str): cell.data_type='s'
            wb.save(xlsx); wb.close()
            check=load_workbook(xlsx,read_only=True); assert check.active.max_row==len(rows)+1; check.close()
        log = ['쿠팡 PDF 통합 처리 결과',f'라벨 {counts["라벨"]}개 / 명세서 {counts["명세서"]}개', '']
        log += [f"[{r['status']}] {r['file']} → {r.get('output','')} {r.get('message','')}" for r in records]
        (stage/'처리결과.txt').write_text('\n'.join(log),encoding='utf-8-sig')
        stage.rename(final)
    return {'folder':str(final),'counts':counts,'records':records,'excel':bool(rows)}
