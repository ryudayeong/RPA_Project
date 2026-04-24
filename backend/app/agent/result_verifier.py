"""
ResultVerifier — 실행 완료 후 출력파일을 분석하여 성공 여부를 LLM으로 판단

지원 파일 타입:
  - 텍스트 (.txt, .json, .csv, .log) — 내용 미리보기
  - 엑셀 (.xlsx, .xls) — openpyxl로 첫 20행 추출
  - 이미지 (.png, .jpg) — 해상도 메타데이터 (struct, Pillow 불필요)
"""

import os
import re
import json
import struct
from typing import Dict, Any, Optional, Tuple

try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

from .llm_client import BaseLLMClient


class ResultVerifier:
    def __init__(self, llm_client: BaseLLMClient):
        self.llm = llm_client

    # 자격증명 마스킹 패턴 (instruction에서 비밀번호 제거)
    _CREDENTIAL_MASK_PATTERNS = [
        re.compile(r'(\S+)\s*/\s*(\S+)\s*(?:로|으로)\s*로그인'),
        re.compile(r'(비밀번호|password|pw)\s*[:：]?\s*\S+', re.IGNORECASE),
    ]

    @staticmethod
    def _sanitize_instruction(instruction: str) -> str:
        """instruction에서 자격증명 정보를 마스킹한다."""
        sanitized = instruction
        # "아이디/비밀번호로 로그인" → "****/****로 로그인"
        sanitized = re.sub(
            r'(\S+)\s*/\s*(\S+)\s*((?:로|으로)\s*로그인)',
            r'****/****\3',
            sanitized,
        )
        # "비밀번호: xxx" → "비밀번호: ****"
        sanitized = re.sub(
            r'(비밀번호|password|pw)\s*([:：]\s*)\S+',
            r'\1\2****',
            sanitized,
            flags=re.IGNORECASE,
        )
        # "아이디: xxx" → "아이디: ****"
        sanitized = re.sub(
            r'(아이디|id)\s*([:：]\s*)\S+',
            r'\1\2****',
            sanitized,
            flags=re.IGNORECASE,
        )
        return sanitized

    async def verify(self, execution, instruction: str) -> Dict[str, Any]:
        """
        실행 결과를 LLM으로 검증.
        반환: {"verdict": "success"|"partial"|"failed", "reasoning": "..."}
        """
        output_path = execution.output_path
        status = execution.status
        error_message = execution.error_message

        # 자격증명 마스킹 후 LLM에 전달
        safe_instruction = self._sanitize_instruction(instruction)

        files_info = self._scan_output(output_path) if output_path else []

        messages = [
            {
                "role": "system",
                "content": (
                    "당신은 RPA 실행 결과를 검증하는 전문가입니다.\n"
                    "실행 상태, 출력 파일, 에러 정보를 종합하여 성공 여부를 판단하세요.\n\n"
                    "반드시 아래 JSON 형식으로만 응답하세요:\n"
                    '{"verdict": "success|partial|failed", "reasoning": "판단 근거..."}\n\n'
                    "기준:\n"
                    "- success: 지시에 맞는 결과물이 정상 생성됨\n"
                    "- partial: 일부 성공했으나 누락/불완전한 부분 존재\n"
                    "- failed: 실행 실패 또는 결과물 없음"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"[사용자 지시]\n{safe_instruction}\n\n"
                    f"[실행 상태] {status}\n"
                    f"[에러 메시지] {error_message or '없음'}\n\n"
                    f"[출력 파일]\n{self._format_files(files_info)}"
                ),
            },
        ]

        try:
            resp = await self.llm.chat(messages, temperature=0.1)
            return self._parse_response(resp["content"])
        except Exception as e:
            return {"verdict": "failed", "reasoning": f"검증 중 LLM 호출 오류: {str(e)}"}

    # ── 파일 스캔 ──

    def _scan_output(self, output_path: str) -> list:
        """출력 폴더의 파일 목록 + 텍스트/엑셀/이미지 미리보기"""
        if not os.path.exists(output_path):
            return []

        files = []
        for name in os.listdir(output_path):
            fpath = os.path.join(output_path, name)
            if not os.path.isfile(fpath):
                continue

            info: Dict[str, Any] = {
                "name": name,
                "size": os.path.getsize(fpath),
            }

            lower_name = name.lower()

            # 엑셀 파일: openpyxl로 첫 20행 미리보기
            if lower_name.endswith((".xlsx", ".xls")) and HAS_OPENPYXL:
                try:
                    preview = self._read_excel_preview(fpath, max_rows=20)
                    info["preview"] = preview if preview else "(빈 엑셀 파일)"
                    info["type"] = "excel"
                except Exception:
                    info["type"] = "excel"
                    info["preview"] = "(엑셀 파일 읽기 실패)"

            # 이미지 파일: 해상도 메타데이터
            elif lower_name.endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp")):
                info["type"] = "image"
                dimensions = self._get_image_dimensions(fpath)
                if dimensions:
                    info["dimensions"] = dimensions
                    info["preview"] = (
                        f"이미지 파일 ({dimensions[0]}x{dimensions[1]}px, "
                        f"{info['size']:,} bytes)"
                    )
                else:
                    info["preview"] = f"이미지 파일 ({info['size']:,} bytes)"

            # 텍스트/JSON/CSV/로그 파일 (10KB 이하)
            elif info["size"] <= 10240 and lower_name.endswith(
                (".txt", ".json", ".csv", ".log")
            ):
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        info["preview"] = f.read()[:3000]
                    info["type"] = "text"
                except Exception:
                    pass

            files.append(info)

        return files

    def _read_excel_preview(self, fpath: str, max_rows: int = 20) -> str:
        """엑셀 파일의 첫 N행을 텍스트로 변환"""
        wb = openpyxl.load_workbook(fpath, data_only=True, read_only=True)
        lines = []

        for sheet_name in wb.sheetnames[:3]:
            ws = wb[sheet_name]
            lines.append(f"[시트: {sheet_name}]")

            row_count = 0
            for row in ws.iter_rows(values_only=True):
                if row_count >= max_rows:
                    lines.append("  ... (이후 행 생략)")
                    break
                cells = [str(c) if c is not None else "" for c in row]
                lines.append("  | ".join(cells))
                row_count += 1

            if row_count == 0:
                lines.append("  (빈 시트)")
            lines.append("")

        wb.close()
        result = "\n".join(lines)
        return result[:3000]

    @staticmethod
    def _get_image_dimensions(fpath: str) -> Optional[Tuple[int, int]]:
        """이미지 파일의 가로x세로 크기를 파싱 (Pillow 없이 struct 사용)"""
        try:
            with open(fpath, "rb") as f:
                header = f.read(32)

            # PNG: IHDR 청크에서 width/height 추출
            if header[:8] == b'\x89PNG\r\n\x1a\n':
                w, h = struct.unpack('>II', header[16:24])
                return (w, h)

            # JPEG: SOF0/SOF1/SOF2 마커에서 추출
            if header[:2] == b'\xff\xd8':
                with open(fpath, "rb") as f:
                    f.read(2)
                    while True:
                        marker = f.read(2)
                        if len(marker) < 2 or marker[0] != 0xFF:
                            break
                        if marker[1] in (0xC0, 0xC1, 0xC2):
                            f.read(3)
                            h, w = struct.unpack('>HH', f.read(4))
                            return (w, h)
                        length_data = f.read(2)
                        if len(length_data) < 2:
                            break
                        length = struct.unpack('>H', length_data)[0]
                        f.read(length - 2)
        except Exception:
            pass
        return None

    # ── 포맷 ──

    def _format_files(self, files_info: list) -> str:
        if not files_info:
            return "(출력 파일 없음)"

        lines = []
        for f in files_info:
            ftype = f.get("type", "unknown")
            line = f"- {f['name']} ({f['size']:,} bytes, 타입: {ftype})"
            if "dimensions" in f:
                w, h = f["dimensions"]
                line += f" [{w}x{h}px]"
            if "preview" in f:
                preview = f["preview"][:800]
                line += f"\n  미리보기:\n  {preview}"
            lines.append(line)
        return "\n".join(lines)

    def _parse_response(self, text: str) -> dict:
        text = text.strip()
        if "```" in text:
            import re
            match = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
            if match:
                text = match.group(1).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"verdict": "failed", "reasoning": f"검증 응답 파싱 실패: {text[:200]}"}
