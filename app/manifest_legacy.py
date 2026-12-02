"""Page transformation functions preserved verbatim from supplied v12."""
from __future__ import annotations
import re,time
from pathlib import Path
import fitz

def normalize_text(text: str) -> str:
    """띄어쓰기·줄바꿈 차이 때문에 인식이 실패하지 않도록 정리합니다."""
    return re.sub(r"\s+", "", text or "").lower()

def clean_display_name(pdf_path: Path) -> str:
    """파일명에서 확장자와 '(명세서)' 문구를 제거합니다."""
    name = pdf_path.stem
    name = re.sub(r"\s*\(\s*명세서\s*\)\s*$", "", name, flags=re.IGNORECASE)
    return name.strip()

def classify_pages(doc: fitz.Document) -> tuple[list[tuple[int, str]], list[int]]:
    """
    마지막 QR 페이지, 출입확인서, 업체 보관용, 쿠팡 제출용 순으로 분류합니다.
    제목 없는 연속 페이지는 직전 문서 종류를 이어받습니다.
    """
    page_types: list[str | None] = [None] * doc.page_count
    last_index = doc.page_count - 1

    for page_index in range(doc.page_count):
        page = doc.load_page(page_index)
        text = normalize_text(page.get_text("text"))

        is_last_qr = (
            page_index == last_index
            and (
                "qrcode" in text
                or "qr코드" in text
                or ("qr" in text and "하차접수" in text)
            )
        )

        if is_last_qr:
            page_types[page_index] = "QR코드"
        elif "shipmentmanifest" in text or "출입확인" in text:
            page_types[page_index] = "출입확인서"
        elif "업체보관용" in text:
            page_types[page_index] = "업체 보관용"
        elif "쿠팡제출용" in text:
            page_types[page_index] = "쿠팡 제출용"

    previous_type: str | None = None
    for page_index in range(doc.page_count):
        current_type = page_types[page_index]

        if current_type is not None:
            previous_type = current_type
            continue

        if previous_type in {"출입확인서", "업체 보관용", "쿠팡 제출용"}:
            page_types[page_index] = previous_type
        else:
            page_types[page_index] = "기타"

    qr_pages: list[int] = []
    manifest_pages: list[int] = []
    vendor_pages: list[int] = []
    coupang_pages: list[int] = []
    unknown_pages: list[int] = []

    for page_index, doc_type in enumerate(page_types):
        if doc_type == "QR코드":
            qr_pages.append(page_index)
        elif doc_type == "출입확인서":
            manifest_pages.append(page_index)
        elif doc_type == "업체 보관용":
            vendor_pages.append(page_index)
        elif doc_type == "쿠팡 제출용":
            coupang_pages.append(page_index)
        else:
            unknown_pages.append(page_index)

    ordered: list[tuple[int, str]] = []
    ordered.extend((i, "QR코드") for i in qr_pages)
    ordered.extend((i, "출입확인서") for i in manifest_pages)
    ordered.extend((i, "업체 보관용") for i in vendor_pages)
    ordered.extend((i, "쿠팡 제출용") for i in coupang_pages)
    ordered.extend((i, "기타") for i in unknown_pages)

    return ordered, unknown_pages

def find_korean_font() -> Path:
    candidates = [
        Path(r"C:\Windows\Fonts\malgun.ttf"),
        Path(r"C:\Windows\Fonts\malgunsl.ttf"),
        Path(r"C:\Windows\Fonts\gulim.ttc"),
        Path(r"C:\Windows\Fonts\batang.ttc"),
    ]
    for font_path in candidates:
        if font_path.exists():
            return font_path
    raise FileNotFoundError(
        "한글 글꼴을 찾지 못했습니다. "
        r"C:\Windows\Fonts\malgun.ttf 파일이 있는지 확인해주세요."
    )

def add_footer(
    page: fitz.Page,
    label: str,
    current_page: int,
    total_pages: int,
    font_path: Path,
) -> None:
    footer = f"{label} - {current_page}/{total_pages}"

    # 페이지 아래쪽 오른쪽에 7pt 크기로 표시합니다.
    page_width = page.rect.width
    page_height = page.rect.height
    box = fitz.Rect(20, page_height - 22, page_width - 18, page_height - 7)

    font_name = "KoreanFooter"
    page.insert_font(fontname=font_name, fontfile=str(font_path))
    result = page.insert_textbox(
        box,
        footer,
        fontsize=7,
        fontname=font_name,
        align=fitz.TEXT_ALIGN_RIGHT,
        color=(0, 0, 0),
        overlay=True,
    )
    if result < 0:
        raise RuntimeError(f"하단 문구가 페이지 영역에 들어가지 못했습니다: {footer}")

def add_footer_text_only(
    page: fitz.Page,
    label: str,
    font_path: Path,
) -> None:
    """QR코드·출입확인서처럼 페이지 번호 없이 문서명만 표시합니다."""
    page_width = page.rect.width
    page_height = page.rect.height
    box = fitz.Rect(20, page_height - 22, page_width - 18, page_height - 7)

    font_name = "KoreanFooterTextOnly"
    page.insert_font(fontname=font_name, fontfile=str(font_path))
    result = page.insert_textbox(
        box,
        label,
        fontsize=7,
        fontname=font_name,
        align=fitz.TEXT_ALIGN_RIGHT,
        color=(0, 0, 0),
        overlay=True,
    )
    if result < 0:
        raise RuntimeError(f"하단 문구가 페이지 영역에 들어가지 못했습니다: {label}")

def process_one_pdf(
    source_path: Path,
    merged_doc: fitz.Document,
    font_path: Path,
    log_lines: list[str],
) -> bool:
    start_time = time.perf_counter()
    source_doc = None
    reordered = None
    try:
        source_doc = fitz.open(source_path)
        if source_doc.page_count == 0:
            raise ValueError("페이지가 없는 PDF입니다.")

        ordered_pages, unknown_pages = classify_pages(source_doc)
        if not ordered_pages:
            raise ValueError("출력할 페이지를 찾지 못했습니다.")

        display_name = clean_display_name(source_path)
        total_output_pages = len(ordered_pages)
        numbered_types = {"업체 보관용", "쿠팡 제출용", "기타"}
        numbered_total = sum(1 for _, k in ordered_pages if k in numbered_types)
        type_counts = {k: sum(1 for _, typ in ordered_pages if typ == k)
                       for k in ("QR코드", "출입확인서", "업체 보관용", "쿠팡 제출용", "기타")}
        log_lines.append(
            f"[처리] {source_path.name} / 전체 {total_output_pages}페이지 / "
            f"채번 대상 {numbered_total}페이지"
        )
        log_lines.append(
            f"  [구성] QR {type_counts['QR코드']}장 / "
            f"출입확인서 {type_counts['출입확인서']}장 / "
            f"업체 보관용 {type_counts['업체 보관용']}장 / "
            f"쿠팡 제출용 {type_counts['쿠팡 제출용']}장 / "
            f"기타 {type_counts['기타']}장"
        )
        if unknown_pages:
            human_pages = ", ".join(str(i + 1) for i in unknown_pages)
            log_lines.append(
                f"  [주의] 분류하지 못한 원본 페이지: {human_pages} "
                "(맨 뒤에 기타로 포함)"
            )

        # 원본 한 페이지씩 통합본에 반복 추가하지 않습니다.
        # 한 파일 내부에서 먼저 페이지 순서를 재배치한 다음 통합본에 한 번만 추가합니다.
        reordered = fitz.open()
        reordered.insert_pdf(source_doc, links=False, annots=True)
        reordered.select([page_i for page_i, _ in ordered_pages])

        numbered_index = 0
        for output_index, (source_index, doc_type) in enumerate(ordered_pages, 1):
            page = reordered.load_page(output_index - 1)
            label = f"{display_name}({doc_type})"
            if doc_type in numbered_types:
                numbered_index += 1
                add_footer(page, label, numbered_index, numbered_total, font_path)
                footer_log = f"채번 {numbered_index}/{numbered_total}"
            else:
                add_footer_text_only(page, label, font_path)
                footer_log = "문서명만 표시 / 채번 제외"
            log_lines.append(
                f"  출력 {output_index}/{total_output_pages} <- "
                f"원본 {source_index + 1}페이지 / {doc_type} / {footer_log}"
            )

        merged_doc.insert_pdf(reordered, links=False, annots=True)
        elapsed = time.perf_counter() - start_time
        log_lines.append(f"  [소요시간] PDF 분류·정렬·채번·병합 {elapsed:.2f}초")
        return True
    except Exception as exc:
        log_lines.append(f"[오류] {source_path.name}: {exc}")
        return False
    finally:
        if reordered is not None:
            reordered.close()
        if source_doc is not None:
            source_doc.close()
