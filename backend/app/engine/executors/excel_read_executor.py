import openpyxl
from .base import BaseExecutor


class ExcelReadExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        file_path = resolver.resolve(params.get("file_path"))
        sheet_name = params.get("sheet_name", "Sheet1")

        # 엑셀 파일 열기
        wb = openpyxl.load_workbook(file_path, data_only=True)
        sheet = wb[sheet_name]

        # 데이터를 리스트로 변환
        data = []
        headers = [cell.value for cell in sheet[1]]  # 첫 줄은 제목

        for row in sheet.iter_rows(min_row=2, values_only=True):
            data.append(dict(zip(headers, row)))

        # 추출한 데이터를 resolver 컨텍스트에 저장 (나중에 {{excel_data}}로 사용 가능)
        resolver.context["excel_data"] = data

        return {
            "status": "success",
            "row_count": len(data),
            "message": f"{len(data)}개의 행을 읽어왔습니다.",
        }
