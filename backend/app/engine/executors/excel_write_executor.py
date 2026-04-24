"""
Excel 쓰기 실행기 (Enhanced Edition)

기능:
  - dict 리스트 → 자동 헤더 생성
  - 헤더 스타일링 (볼드, 배경색, 테두리)
  - 자동 컬럼 너비 조정
  - 데이터 유형별 자동 서식 (숫자, 날짜)
  - 다중 시트 지원
  - append 모드 (기존 파일에 데이터 추가)
  - 필터 자동 추가

params:
  filePath       (필수) 출력 파일 경로
  data           (필수) 데이터 (JSON 배열 또는 변수 참조)
  sheet          시트명 (기본: "Sheet1")
  mode           "create" | "append" (기본: "create")
  include_header 헤더 포함 여부 (기본: "true")
  style          스타일 적용 여부 (기본: "true")
  auto_filter    자동 필터 추가 (기본: "true")
  title          시트 상단 제목 (선택)
  variable_name  결과를 저장할 변수명 (선택)
"""

import json
import os
import re
from datetime import datetime

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from .base import BaseExecutor


class ExcelWriteExecutor(BaseExecutor):

    # 헤더 스타일 상수
    HEADER_FONT = Font(name="맑은 고딕", bold=True, size=11, color="FFFFFF")
    HEADER_FILL = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
    HEADER_ALIGNMENT = Alignment(horizontal="center", vertical="center", wrap_text=True)
    HEADER_BORDER = Border(
        left=Side(style="thin", color="FFFFFF"),
        right=Side(style="thin", color="FFFFFF"),
        top=Side(style="thin", color="FFFFFF"),
        bottom=Side(style="medium", color="1F3864"),
    )

    TITLE_FONT = Font(name="맑은 고딕", bold=True, size=14, color="1F3864")
    DATA_FONT = Font(name="맑은 고딕", size=10)
    DATA_ALIGNMENT = Alignment(vertical="center", wrap_text=False)
    EVEN_ROW_FILL = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")

    # 컬럼 너비 제한
    MIN_COL_WIDTH = 8
    MAX_COL_WIDTH = 50

    async def execute(self, page, params, resolver):
        file_path = resolver.resolve(params.get("filePath"))
        sheet_name = resolver.resolve(params.get("sheet", "Sheet1"))
        data_raw = resolver.resolve(params.get("data", "[]"))
        mode = params.get("mode", "create").lower()
        include_header = str(params.get("include_header", "true")).lower() in ("true", "1", "yes")
        apply_style = str(params.get("style", "true")).lower() in ("true", "1", "yes")
        auto_filter = str(params.get("auto_filter", "true")).lower() in ("true", "1", "yes")
        title = resolver.resolve(params.get("title", ""))
        variable_name = params.get("variable_name", "")

        # 실행별 output 경로 사용
        output_path = resolver.context.get("__output_path__", "")
        if output_path and file_path and not os.path.isabs(file_path):
            file_path = os.path.join(output_path, os.path.basename(file_path))

        # 데이터 파싱
        data = self._parse_data(data_raw)

        if not data:
            print(f"[ExcelWrite] 경고: 저장할 데이터가 비어있습니다! (sheet={sheet_name})")

        os.makedirs(os.path.dirname(file_path) if os.path.dirname(file_path) else ".", exist_ok=True)

        # 워크북 생성/로드
        if mode == "append" and os.path.exists(file_path):
            wb = openpyxl.load_workbook(file_path)
        else:
            wb = openpyxl.Workbook()
            wb.active.title = sheet_name

        # 시트 선택/생성
        if sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
        else:
            ws = wb.create_sheet(sheet_name)

        # 기본 시트(Sheet)가 빈 채로 남아있으면 삭제
        if "Sheet" in wb.sheetnames and wb["Sheet"].max_row == 1 and wb["Sheet"].max_column == 1:
            if sheet_name != "Sheet":
                try:
                    del wb["Sheet"]
                except Exception:
                    pass

        # 헤더 추출
        headers = self._extract_headers(data)
        start_row = 1

        # 제목 행
        if title:
            ws.cell(row=1, column=1, value=title)
            if apply_style:
                ws.cell(row=1, column=1).font = self.TITLE_FONT
                ws.merge_cells(
                    start_row=1, start_column=1,
                    end_row=1, end_column=max(len(headers), 1)
                )
            start_row = 3  # 제목 아래 한 줄 공백

        # append 모드: 기존 데이터 아래에 추가
        if mode == "append" and ws.max_row > 1:
            start_row = ws.max_row + 1
            include_header = False  # 이미 헤더가 있으므로

        # 헤더 작성
        if include_header and headers:
            for col_idx, header in enumerate(headers, 1):
                cell = ws.cell(row=start_row, column=col_idx, value=header)
                if apply_style:
                    cell.font = self.HEADER_FONT
                    cell.fill = self.HEADER_FILL
                    cell.alignment = self.HEADER_ALIGNMENT
                    cell.border = self.HEADER_BORDER
            start_row += 1

        # 데이터 작성
        rows_written = 0
        for row_idx, row_data in enumerate(data):
            row_values = self._extract_row_values(row_data, headers)
            for col_idx, value in enumerate(row_values, 1):
                cell = ws.cell(row=start_row + row_idx, column=col_idx, value=value)
                if apply_style:
                    cell.font = self.DATA_FONT
                    cell.alignment = self.DATA_ALIGNMENT
                    # 짝수 행 배경색
                    if row_idx % 2 == 1:
                        cell.fill = self.EVEN_ROW_FILL
                    # 숫자 서식
                    if isinstance(value, (int, float)):
                        cell.number_format = '#,##0' if isinstance(value, int) else '#,##0.00'
            rows_written += 1

        # 자동 컬럼 너비
        if headers:
            self._auto_column_width(ws, headers, data, start_row - (1 if include_header else 0))

        # 자동 필터
        if auto_filter and headers and rows_written > 0:
            header_row = start_row - 1 if include_header else start_row
            last_col = get_column_letter(len(headers))
            last_row = start_row + rows_written - 1
            ws.auto_filter.ref = f"A{header_row}:{last_col}{last_row}"

        # 틀 고정 (헤더 아래)
        if include_header and headers:
            ws.freeze_panes = f"A{start_row}"

        # 저장
        wb.save(file_path)
        file_size = os.path.getsize(file_path)
        print(f"[ExcelWrite] 저장 완료: {file_path}, {rows_written}행, "
              f"시트={sheet_name}, 크기={file_size:,}bytes")

        result = {
            "status": "success",
            "file_path": file_path,
            "rows_written": rows_written,
            "columns": len(headers),
            "sheet_name": sheet_name,
            "file_size": file_size,
        }

        # 결과 변수에 파일 경로 저장
        if variable_name:
            resolver.context[variable_name] = file_path

        return result

    # ──────────────────────────────────────────────
    #  헬퍼 메서드
    # ──────────────────────────────────────────────

    def _parse_data(self, data_raw) -> list:
        """데이터를 리스트로 파싱."""
        if isinstance(data_raw, list):
            return data_raw
        if isinstance(data_raw, str):
            try:
                parsed = json.loads(data_raw)
                if isinstance(parsed, list):
                    return parsed
            except (json.JSONDecodeError, ValueError):
                print(f"[ExcelWrite] JSON 파싱 실패: {data_raw[:200]}")
        return []

    def _extract_headers(self, data: list) -> list:
        """데이터에서 헤더 추출. dict 리스트이면 키를 헤더로."""
        if not data:
            return []

        # dict 리스트: 모든 행의 키를 합집합으로 수집
        if isinstance(data[0], dict):
            headers = []
            seen = set()
            for row in data:
                for key in row.keys():
                    if key not in seen:
                        headers.append(key)
                        seen.add(key)
            return headers

        # list 리스트: 첫 번째 행이 문자열이면 헤더로 사용
        if isinstance(data[0], list) and len(data) > 1:
            if all(isinstance(cell, str) for cell in data[0]):
                return data[0]
            return [f"Column {i+1}" for i in range(len(data[0]))]

        # 단순 문자열/숫자 리스트: 자동 헤더 생성
        if isinstance(data[0], (str, int, float)):
            return ["값"]

        return []

    def _extract_row_values(self, row_data, headers: list) -> list:
        """행 데이터를 헤더 순서에 맞춰 값 리스트로 변환."""
        if isinstance(row_data, dict):
            return [self._format_value(row_data.get(h, "")) for h in headers]
        if isinstance(row_data, list):
            return [self._format_value(v) for v in row_data]
        # 단순 값 (str, int, float): 단일 컬럼 행으로 처리
        return [self._format_value(row_data)]

    def _format_value(self, value):
        """셀 값 포맷 — 숫자 문자열은 숫자로 변환."""
        if value is None:
            return ""
        if isinstance(value, (int, float)):
            return value
        if isinstance(value, str):
            # 숫자 문자열 변환
            stripped = value.strip().replace(",", "")
            if re.match(r'^-?\d+$', stripped):
                try:
                    return int(stripped)
                except ValueError:
                    pass
            if re.match(r'^-?\d+\.\d+$', stripped):
                try:
                    return float(stripped)
                except ValueError:
                    pass
            # 가격 형태 (₩1,234 또는 ¥1,234)
            price_match = re.match(r'^[₩¥$€£]?\s*([\d,]+)\s*원?$', value.strip())
            if price_match:
                try:
                    return int(price_match.group(1).replace(",", ""))
                except ValueError:
                    pass
        if isinstance(value, (list, dict)):
            return json.dumps(value, ensure_ascii=False)
        return str(value)

    def _auto_column_width(self, ws, headers: list, data: list, data_start_row: int):
        """데이터 내용 기반 자동 컬럼 너비 조정."""
        for col_idx, header in enumerate(headers, 1):
            # 헤더 길이
            max_len = len(str(header))

            # 데이터 중 최대 길이 (최대 50행만 샘플링)
            sample_rows = data[:50]
            for row in sample_rows:
                if isinstance(row, dict):
                    val = str(row.get(header, ""))
                elif isinstance(row, list) and col_idx - 1 < len(row):
                    val = str(row[col_idx - 1])
                else:
                    val = ""
                max_len = max(max_len, len(val))

            # CJK 문자는 너비 2로 계산
            adjusted_width = min(
                max(max_len * 1.2 + 2, self.MIN_COL_WIDTH),
                self.MAX_COL_WIDTH
            )

            col_letter = get_column_letter(col_idx)
            ws.column_dimensions[col_letter].width = adjusted_width
