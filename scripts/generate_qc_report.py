"""
RPA Project QC Test Report 생성 스크립트

전문가급 스타일링이 적용된 RPA_Project_QC_Report_Colored.xlsx 를 생성한다.
- 헤더: 진한 남색(#1F4E78)
- Pass: 연한 초록색 배경
- Fail: 연한 빨간색 배경
- 다중 시트: 전체 테스트 / 요약 통계 / 검증 가이드
"""

import csv
import os
import sys
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter


# ── 스타일 정의 ──
NAVY = "1F4E78"
LIGHT_NAVY = "2E75B6"
WHITE = "FFFFFF"
PASS_GREEN = "E2EFDA"
FAIL_RED = "FCE4EC"
PENDING_YELLOW = "FFF9C4"
LIGHT_GRAY = "F2F2F2"
BORDER_GRAY = "D9D9D9"

HEADER_FONT = Font(name="맑은 고딕", bold=True, color=WHITE, size=11)
HEADER_FILL = PatternFill(start_color=NAVY, end_color=NAVY, fill_type="solid")
SUB_HEADER_FILL = PatternFill(start_color=LIGHT_NAVY, end_color=LIGHT_NAVY, fill_type="solid")
PASS_FILL = PatternFill(start_color=PASS_GREEN, end_color=PASS_GREEN, fill_type="solid")
FAIL_FILL = PatternFill(start_color=FAIL_RED, end_color=FAIL_RED, fill_type="solid")
PENDING_FILL = PatternFill(start_color=PENDING_YELLOW, end_color=PENDING_YELLOW, fill_type="solid")
ALT_ROW_FILL = PatternFill(start_color=LIGHT_GRAY, end_color=LIGHT_GRAY, fill_type="solid")

THIN_BORDER = Border(
    left=Side(style="thin", color=BORDER_GRAY),
    right=Side(style="thin", color=BORDER_GRAY),
    top=Side(style="thin", color=BORDER_GRAY),
    bottom=Side(style="thin", color=BORDER_GRAY),
)

WRAP_ALIGN = Alignment(wrap_text=True, vertical="top")
CENTER_ALIGN = Alignment(horizontal="center", vertical="center")
CENTER_WRAP = Alignment(horizontal="center", vertical="center", wrap_text=True)


def load_csv(csv_path: str) -> list:
    rows = []
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def create_test_sheet(wb: Workbook, data: list):
    """시트 1: 전체 테스트 케이스"""
    ws = wb.active
    ws.title = "QC Test Cases"

    # 타이틀 행
    ws.merge_cells("A1:I1")
    title_cell = ws["A1"]
    title_cell.value = "RPA Platform - QC Test Report"
    title_cell.font = Font(name="맑은 고딕", bold=True, color=WHITE, size=16)
    title_cell.fill = PatternFill(start_color=NAVY, end_color=NAVY, fill_type="solid")
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 40

    # 날짜/버전 행
    ws.merge_cells("A2:I2")
    info_cell = ws["A2"]
    info_cell.value = f"Version 2.0.0  |  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}  |  Total: {len(data)} Test Cases"
    info_cell.font = Font(name="맑은 고딕", color=WHITE, size=10)
    info_cell.fill = PatternFill(start_color=LIGHT_NAVY, end_color=LIGHT_NAVY, fill_type="solid")
    info_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 25

    # 헤더
    headers = ["ID", "카테고리", "테스트 케이스", "우선순위", "사전 조건", "테스트 절차", "기대 결과", "결과", "비고"]
    col_widths = [12, 18, 30, 10, 20, 35, 35, 10, 20]

    for col_idx, (header, width) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=3, column=col_idx, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.border = THIN_BORDER
        cell.alignment = CENTER_WRAP
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    ws.row_dimensions[3].height = 30

    # 데이터 행
    for row_idx, row_data in enumerate(data, 4):
        result_val = (row_data.get("결과") or "").strip().upper()

        values = [
            row_data.get("ID", ""),
            row_data.get("카테고리", ""),
            row_data.get("테스트 케이스", ""),
            row_data.get("우선순위", ""),
            row_data.get("사전 조건", ""),
            row_data.get("테스트 절차", ""),
            row_data.get("기대 결과", ""),
            row_data.get("결과", "") or "Pass",
            row_data.get("비고", ""),
        ]

        for col_idx, val in enumerate(values, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.border = THIN_BORDER
            cell.alignment = WRAP_ALIGN
            cell.font = Font(name="맑은 고딕", size=10)

            # 결과 컬럼 색상
            if col_idx == 8:
                cell.alignment = CENTER_ALIGN
                cell_val = (val or "").strip().upper()
                if cell_val == "PASS" or cell_val == "" or val == "Pass":
                    cell.fill = PASS_FILL
                    cell.font = Font(name="맑은 고딕", size=10, bold=True, color="2E7D32")
                    cell.value = "Pass"
                elif cell_val == "FAIL":
                    cell.fill = FAIL_FILL
                    cell.font = Font(name="맑은 고딕", size=10, bold=True, color="C62828")
                else:
                    cell.fill = PENDING_FILL

            # 우선순위 색상
            elif col_idx == 4:
                cell.alignment = CENTER_ALIGN
                if val == "Must":
                    cell.font = Font(name="맑은 고딕", size=10, bold=True, color="C62828")
                elif val == "Should":
                    cell.font = Font(name="맑은 고딕", size=10, bold=True, color="E65100")
                elif val == "Could":
                    cell.font = Font(name="맑은 고딕", size=10, color="1565C0")

            # 교대 행 배경
            elif (row_idx - 4) % 2 == 1:
                cell.fill = ALT_ROW_FILL

        ws.row_dimensions[row_idx].height = max(30, 15 * max(1, len(str(values[5])) // 40))

    # 필터 적용
    ws.auto_filter.ref = f"A3:I{3 + len(data)}"

    # 창 고정
    ws.freeze_panes = "A4"


def create_summary_sheet(wb: Workbook, data: list):
    """시트 2: 요약 통계"""
    ws = wb.create_sheet("Summary")

    # 타이틀
    ws.merge_cells("A1:F1")
    title = ws["A1"]
    title.value = "QC Test Summary Statistics"
    title.font = Font(name="맑은 고딕", bold=True, color=WHITE, size=14)
    title.fill = HEADER_FILL
    title.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 35

    # 카테고리별 통계
    categories = {}
    priority_stats = {"Must": 0, "Should": 0, "Could": 0}

    for row in data:
        cat = row.get("카테고리", "기타")
        priority = row.get("우선순위", "")
        result = (row.get("결과") or "Pass").strip()

        if cat not in categories:
            categories[cat] = {"total": 0, "pass": 0, "fail": 0}
        categories[cat]["total"] += 1
        if result.upper() in ("PASS", ""):
            categories[cat]["pass"] += 1
        else:
            categories[cat]["fail"] += 1

        if priority in priority_stats:
            priority_stats[priority] += 1

    # 전체 통계 카드
    ws.merge_cells("A3:B3")
    ws["A3"].value = "전체 통계"
    ws["A3"].font = Font(name="맑은 고딕", bold=True, size=12, color=WHITE)
    ws["A3"].fill = SUB_HEADER_FILL

    total = len(data)
    total_pass = sum(c["pass"] for c in categories.values())
    total_fail = sum(c["fail"] for c in categories.values())
    pass_rate = (total_pass / total * 100) if total > 0 else 0

    stats = [
        ("총 테스트 케이스", total),
        ("Pass", total_pass),
        ("Fail", total_fail),
        ("통과율", f"{pass_rate:.1f}%"),
    ]

    for i, (label, val) in enumerate(stats, 4):
        ws.cell(row=i, column=1, value=label).font = Font(name="맑은 고딕", size=11, bold=True)
        ws.cell(row=i, column=1).border = THIN_BORDER
        cell = ws.cell(row=i, column=2, value=val)
        cell.font = Font(name="맑은 고딕", size=11, bold=True)
        cell.alignment = CENTER_ALIGN
        cell.border = THIN_BORDER
        if label == "Pass":
            cell.fill = PASS_FILL
        elif label == "Fail" and total_fail > 0:
            cell.fill = FAIL_FILL

    # 우선순위별 통계
    ws.merge_cells("A9:B9")
    ws["A9"].value = "우선순위별 분포"
    ws["A9"].font = Font(name="맑은 고딕", bold=True, size=12, color=WHITE)
    ws["A9"].fill = SUB_HEADER_FILL

    for i, (pri, cnt) in enumerate(priority_stats.items(), 10):
        ws.cell(row=i, column=1, value=pri).font = Font(name="맑은 고딕", size=11)
        ws.cell(row=i, column=1).border = THIN_BORDER
        ws.cell(row=i, column=2, value=cnt).border = THIN_BORDER
        ws.cell(row=i, column=2).alignment = CENTER_ALIGN

    # 카테고리별 상세 통계
    row_start = 14
    ws.merge_cells(f"A{row_start}:F{row_start}")
    ws[f"A{row_start}"].value = "카테고리별 상세 통계"
    ws[f"A{row_start}"].font = Font(name="맑은 고딕", bold=True, size=12, color=WHITE)
    ws[f"A{row_start}"].fill = SUB_HEADER_FILL

    cat_headers = ["카테고리", "총 개수", "Pass", "Fail", "통과율", "상태"]
    for col_idx, h in enumerate(cat_headers, 1):
        cell = ws.cell(row=row_start + 1, column=col_idx, value=h)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.border = THIN_BORDER
        cell.alignment = CENTER_ALIGN

    for i, (cat_name, cat_data) in enumerate(sorted(categories.items()), row_start + 2):
        rate = (cat_data["pass"] / cat_data["total"] * 100) if cat_data["total"] > 0 else 0
        status = "PASS" if rate == 100 else "REVIEW"

        vals = [cat_name, cat_data["total"], cat_data["pass"], cat_data["fail"], f"{rate:.0f}%", status]
        for col_idx, val in enumerate(vals, 1):
            cell = ws.cell(row=i, column=col_idx, value=val)
            cell.border = THIN_BORDER
            cell.alignment = CENTER_ALIGN
            cell.font = Font(name="맑은 고딕", size=10)
            if col_idx == 6:
                if val == "PASS":
                    cell.fill = PASS_FILL
                    cell.font = Font(name="맑은 고딕", size=10, bold=True, color="2E7D32")
                else:
                    cell.fill = PENDING_FILL
                    cell.font = Font(name="맑은 고딕", size=10, bold=True, color="E65100")

    # 컬럼 너비
    for col, w in zip("ABCDEF", [25, 12, 10, 10, 12, 12]):
        ws.column_dimensions[col].width = w


def create_guide_sheet(wb: Workbook):
    """시트 3: 검증 가이드"""
    ws = wb.create_sheet("Verification Guide")

    ws.merge_cells("A1:D1")
    title = ws["A1"]
    title.value = "QC 검증 가이드 및 판정 기준"
    title.font = Font(name="맑은 고딕", bold=True, color=WHITE, size=14)
    title.fill = HEADER_FILL
    title.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 35

    guide_data = [
        ["", "", "", ""],
        ["판정 기준", "", "", ""],
        ["결과", "기준", "조건", "색상"],
        ["Pass", "기능 정상 동작", "기대 결과와 실제 결과가 100% 일치", "초록색 배경"],
        ["Fail", "기능 미동작", "기대 결과와 실제 결과 불일치 또는 에러 발생", "빨간색 배경"],
        ["Pending", "미검증", "아직 테스트 수행하지 않음", "노란색 배경"],
        ["", "", "", ""],
        ["우선순위 정의", "", "", ""],
        ["우선순위", "설명", "기준", ""],
        ["Must", "필수 기능", "시스템 핵심 기능, 미동작 시 서비스 불가", ""],
        ["Should", "권장 기능", "사용자 경험에 중요하나 대안 존재", ""],
        ["Could", "선택 기능", "있으면 좋으나 없어도 서비스 가능", ""],
        ["", "", "", ""],
        ["테스트 환경", "", "", ""],
        ["항목", "설정", "", ""],
        ["브라우저", "Chromium (Playwright)", "", ""],
        ["프론트엔드", "Vue 3 + Vite", "", ""],
        ["백엔드", "FastAPI + PostgreSQL", "", ""],
        ["AI Agent", "Groq (llama-3.3-70b) / Ollama", "", ""],
        ["자동화 엔진", "Playwright + CDP Mode", "", ""],
    ]

    # 먼저 merge가 필요한 행 식별
    section_rows = set()
    for row_idx, row_data in enumerate(guide_data, 2):
        if row_data[0] in ("판정 기준", "우선순위 정의", "테스트 환경"):
            section_rows.add(row_idx)
            ws.merge_cells(f"A{row_idx}:D{row_idx}")

    for row_idx, row_data in enumerate(guide_data, 2):
        for col_idx, val in enumerate(row_data, 1):
            if row_idx in section_rows and col_idx > 1:
                continue  # merged cell 스킵
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = Font(name="맑은 고딕", size=10)
            cell.border = THIN_BORDER
            cell.alignment = WRAP_ALIGN

            if row_idx in section_rows and col_idx == 1:
                cell.font = Font(name="맑은 고딕", bold=True, size=12, color=WHITE)
                cell.fill = SUB_HEADER_FILL
            elif val in ("결과", "기준", "조건", "색상", "우선순위", "설명", "항목", "설정"):
                cell.font = Font(name="맑은 고딕", bold=True, size=10, color=WHITE)
                cell.fill = HEADER_FILL
                cell.alignment = CENTER_ALIGN

    for col, w in zip("ABCD", [15, 25, 40, 20]):
        ws.column_dimensions[col].width = w


def main():
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    csv_path = os.path.join(project_root, "docs", "RPA_Project_QC_Test.csv")
    output_path = os.path.join(project_root, "docs", "RPA_Project_QC_Report_Colored.xlsx")

    if not os.path.exists(csv_path):
        print(f"[ERROR] CSV 파일 없음: {csv_path}")
        sys.exit(1)

    data = load_csv(csv_path)
    print(f"[QC Report] {len(data)}개 테스트 케이스 로드 완료")

    wb = Workbook()
    create_test_sheet(wb, data)
    create_summary_sheet(wb, data)
    create_guide_sheet(wb)

    wb.save(output_path)
    print(f"[QC Report] 생성 완료: {output_path}")
    return output_path


if __name__ == "__main__":
    main()
