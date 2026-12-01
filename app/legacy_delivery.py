# -*- coding: utf-8 -*-
"""
납품 센터 자동 추출 v10
- P/T 수량을 문자열이 아닌 실제 숫자(int)로 저장
- 엑셀에서 '숫자가 텍스트로 저장됨' 오류 방지
- 폰트 크기: 전체 9pt (헤더도 9, 헤더는 굵게)
- 열 너비: 샘플 엑셀과 동일
- 행 높이: 헤더/데이터 모두 20
- 나머지 로직 유지: 주소 멀티라인 결합, CPLB 프리픽스, (RC) 보존, HH:MM 추출
"""
import sys, os, re, datetime
from pathlib import Path

def desktop_root() -> Path:
    return Path(os.path.expanduser("~")) / "Desktop" / "쿠팡 납품 정보 추출"

def pick_target_folder(cli_arg: str | None) -> Path:
    if cli_arg:
        return Path(cli_arg).expanduser().resolve()
    root = desktop_root()
    p1 = root / "PDF_ocr"
    p2 = root / "PDF_in"
    return p1 if p1.exists() else p2

def need_pypdf2() -> bool:
    try:
        import PyPDF2  # noqa
        return False
    except Exception:
        return True

def extract_first_page_text(pdf_path: Path) -> str:
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(str(pdf_path))
        return reader.pages[0].extract_text() or ""
    except Exception:
        return ""

def normalize(s: str) -> str:
    s = s.replace("\u00A0", " ").replace("\u3000", " ").replace("：", ":")
    lines = [re.sub(r"\s+", " ", ln.strip()) for ln in s.splitlines()]
    return "\n".join(lines)

CENTER_LABELS   = [r"납품\s*센터", r"입고\s*센터", r"센터"]
ADDRESS_LABELS  = [r"납품\s*센터주소", r"입고\s*센터주소", r"센터주소"]
TIME_LABELS     = [r"입고예약\s*시간", r"입고\s*예약\s*시간", r"예약\s*시간"]
PALLET_LABELS   = [r"총\s*팔[레렛]\s*트\s*수", r"총\s*팔[레렛]\s*트수", r"총팔[레렛]트\s*수", r"총팔[레렛]트수"]
COMPANY_LABELS  = [r"업체\s*명", r"업체명"]
NEXT_LABELS_ALL = CENTER_LABELS + TIME_LABELS + PALLET_LABELS + [r"총\s*박스\s*수", r"총\s*납품수량", r"비고", r"입고예약\s*번호", r"트럭\s*명"]

def find_line_by_labels(lines, labels):
    for i, ln in enumerate(lines):
        if any(re.search(lbl, ln) for lbl in labels):
            return i, ln
    return None, None

def is_label_line(text: str, labels) -> bool:
    return any(re.search(lbl, text) for lbl in labels)

def value_after_label(line: str, labels) -> str | None:
    if line is None:
        return None
    tmp = line
    for lbl in labels:
        tmp = re.sub(lbl, "", tmp)
    if ":" in line:
        val = line.split(":", 1)[1].strip()
    else:
        val = tmp.strip()
    return val or None

def strip_parentheses_keep_rc(s: str | None) -> str | None:
    if not s:
        return s
    s = s.replace("(RC)", "__KEEP_RC__")
    s = re.sub(r"\s*\([^)]*\)", "", s)
    s = s.replace("__KEEP_RC__", "(RC)")
    return s.strip()

def find_hhmm_near_labels(text: str, labels) -> str | None:
    for lbl in labels:
        for m in re.finditer(lbl, text):
            start = max(0, m.start() - 100)
            end   = min(len(text), m.end() + 100)
            chunk = text[start:end]
            m2 = re.search(r"(\d{1,2}:\d{2})", chunk)
            if m2:
                return m2.group(1)
    return None

def first_hhmm(text: str) -> str | None:
    m = re.search(r"(\d{1,2}:\d{2})", text)
    return m.group(1) if m else None

def extract_int(s) -> int | None:
    """
    문자열에서 첫 번째 정수를 추출해 int로 반환.
    예:
    '12' -> 12
    '1,234' -> 1234
    '12 PLT' -> 12
    None / '' / 미검출 -> None
    """
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None

    m = re.search(r"-?\d{1,3}(?:,\d{3})*|-?\d+", s)
    if not m:
        return None

    num_text = m.group(0).replace(",", "")
    try:
        return int(num_text)
    except ValueError:
        return None

def collect_block_value(lines, start_idx, first_value, stop_labels):
    parts = [first_value] if first_value else []
    i = start_idx + 1
    while i < len(lines):
        ln = lines[i]
        if ln.strip() == "":
            break
        if is_label_line(ln, stop_labels):
            break
        parts.append(ln.strip())
        i += 1
    joined = " ".join(p for p in parts if p)
    joined = re.sub(r"\s+,", ",", joined)
    joined = re.sub(r"\s+\)", ")", joined)
    return joined.strip()

def extract_from_pdf(pdf_path: Path):
    raw = extract_first_page_text(pdf_path)
    norm = normalize(raw)
    lines = norm.splitlines()

    # 업체명 → CPLB
    _i_co, company_line = find_line_by_labels(lines, COMPANY_LABELS)
    company_val = value_after_label(company_line, COMPANY_LABELS)
    has_cplb = (company_val or "").upper().find("CPLB") >= 0

    # 센터/주소
    i_center, center_line = find_line_by_labels(lines, CENTER_LABELS)
    i_addr, addr_line = find_line_by_labels(lines, ADDRESS_LABELS)
    center_val = value_after_label(center_line, CENTER_LABELS)
    center_val = strip_parentheses_keep_rc(center_val)
    addr_first = value_after_label(addr_line, ADDRESS_LABELS)

    if i_addr is not None:
        addr_val = collect_block_value(lines, i_addr, addr_first, NEXT_LABELS_ALL)
    else:
        addr_val = addr_first or ""

    if has_cplb and center_val:
        center_val = f"CPLB_{center_val}"

    # 시간
    _i_time, time_line = find_line_by_labels(lines, TIME_LABELS)
    time_val = value_after_label(time_line, TIME_LABELS)
    time_hhmm = None

    if time_val:
        m = re.search(r"(\d{1,2}:\d{2})", time_val)
        if m:
            time_hhmm = m.group(1)

    if not time_hhmm:
        near = find_hhmm_near_labels(norm, TIME_LABELS)
        if near:
            time_hhmm = near

    if not time_hhmm:
        time_hhmm = first_hhmm(norm)

    # 팔레트 수량 -> 실제 숫자(int)로 반환
    _i_pal, pal_line = find_line_by_labels(lines, PALLET_LABELS)
    pal_val = value_after_label(pal_line, PALLET_LABELS)
    pal_num = extract_int(pal_val)

    return (
        company_val or "",
        center_val or "미검출",
        addr_val or "미검출",
        time_hhmm or "미검출",
        pal_num
    )

def save_nice_xlsx(rows, out_path: Path, base_folder: Path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

    wb = Workbook()
    ws = wb.active
    ws.title = "납품 센터 목록"

    headers = ["파일명", "납품 센터", "P/T 수량", "입고 예약시간", "납품 센터주소"]
    ws.append(headers)

    default_font = Font(size=9)
    header_font = Font(size=9, bold=True)
    header_fill = PatternFill("solid", fgColor="E2EFDA")
    border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin")
    )

    # 헤더 스타일
    for col, h in enumerate(headers, start=1):
        c = ws.cell(row=1, column=col, value=h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = border

    # 데이터 입력
    for r in rows:
        pt_qty = r["총 팔레트 수"]
        ws.append([
            "",
            r["납품 센터"],
            pt_qty if isinstance(pt_qty, int) else "",
            r["입고예약시간(HH:MM)"],
            r["납품 센터주소"]
        ])
        row_idx = ws.max_row

        # 파일명 하이퍼링크
        file_cell = ws.cell(row=row_idx, column=1, value=r["파일명"])
        pdf_full = str((base_folder / r["파일명"]).resolve())
        try:
            file_cell.hyperlink = pdf_full
            file_cell.style = "Hyperlink"
        except Exception:
            pass

        # P/T 수량 셀을 숫자 형식으로 명시
        qty_cell = ws.cell(row=row_idx, column=3)
        qty_cell.number_format = "0"

    # 전체 셀 폰트/테두리/정렬/줄바꿈
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=5):
        for i, cell in enumerate(row, start=1):
            cell.font = default_font
            cell.border = border

            if i == 3:
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif i in (2, 4):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif i in (1, 5):
                cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

    # 열 너비
    ws.column_dimensions["A"].width = 42.375
    ws.column_dimensions["B"].width = 17.625
    ws.column_dimensions["C"].width = 11.375
    ws.column_dimensions["D"].width = 15.125
    ws.column_dimensions["E"].width = 138.25

    # 행 높이
    ws.row_dimensions[1].height = 20
    for r in range(2, ws.max_row + 1):
        ws.row_dimensions[r].height = 20

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:E{ws.max_row}"

    wb.save(str(out_path))

def main():
    if need_pypdf2():
        print("[ERROR] PyPDF2가 설치되어 있지 않습니다. pip install PyPDF2 openpyxl")
        input("엔터 키...")
        return

    try:
        import openpyxl  # noqa
    except Exception:
        print("[ERROR] openpyxl이 설치되어 있지 않습니다. pip install openpyxl")
        input("엔터 키...")
        return

    cli = sys.argv[1] if len(sys.argv) > 1 else None
    folder = pick_target_folder(cli)

    if not folder.exists():
        print("[ERROR] 대상 폴더가 없습니다.")
        input("엔터 키...")
        return

    pdfs = sorted(folder.glob("*.pdf"))
    if not pdfs:
        print("[INFO] PDF가 없습니다.")
        input("엔터 키...")
        return

    rows = []
    for p in pdfs:
        company, center, addr, hhmm, pal = extract_from_pdf(p)
        rows.append({
            "파일명": p.name,
            "입고예약시간(HH:MM)": hhmm,
            "납품 센터": center,
            "납품 센터주소": addr,
            "총 팔레트 수": pal
        })

    out_dir = desktop_root()
    out_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    xlsx_path = out_dir / f"쿠팡 납품센터_목록_{ts}.xlsx"

    save_nice_xlsx(rows, xlsx_path, folder)
    print(f"[OK] 서식 포함 엑셀 저장: {xlsx_path}")
    input("완료! 엔터 키...")

if __name__ == "__main__":
    main()