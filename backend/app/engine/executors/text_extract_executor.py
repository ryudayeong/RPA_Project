import asyncio
import re
from .base import BaseExecutor


class TextExtractExecutor(BaseExecutor):
    """
    텍스트/속성 추출 실행기.

    지원 기능:
      - inner_text (기본), inner_html, attribute 추출
      - 단일 요소 또는 전체 요소(all=true) 추출
      - 셀렉터 매치 실패 시 최대 3회 재시도 (10초 대기)
      - 추출된 텍스트의 공백 정리 (trim/clean)

    params:
      selector       (필수) CSS 셀렉터
      variable_name  추출값을 저장할 변수명 (기본: "extracted_text")
      all            "true"이면 모든 매칭 요소 추출 (기본: "false")
      extract_type   "text" | "inner_html" | "attribute" (기본: "text")
      attribute_name extract_type="attribute"일 때 추출할 속성명 (예: href, src)
      clean_text     "true"이면 연속 공백/줄바꿈 제거 (기본: "true")
      retry_count    재시도 횟수 (기본: 3)
      retry_timeout  재시도 전체 대기 시간(ms) (기본: 10000)
    """

    DEFAULT_RETRY_COUNT = 3
    DEFAULT_RETRY_TIMEOUT_MS = 10000

    async def execute(self, page, params, resolver):
        selector = resolver.resolve(params.get("selector", ""))
        variable_name = params.get("variable_name", "extracted_text")
        extract_all = str(params.get("all", "false")).lower() in ("true", "1", "yes")
        extract_type = params.get("extract_type", "text").lower()
        attribute_name = params.get("attribute_name", "")
        clean_text = str(params.get("clean_text", "true")).lower() in ("true", "1", "yes")
        retry_count = int(params.get("retry_count", self.DEFAULT_RETRY_COUNT))
        retry_timeout = int(params.get("retry_timeout", self.DEFAULT_RETRY_TIMEOUT_MS))

        if not selector:
            return {
                "status": "error",
                "message": "[TextExtract] selector 파라미터가 비어 있습니다.",
            }

        if extract_type == "attribute" and not attribute_name:
            return {
                "status": "error",
                "message": (
                    "[TextExtract] extract_type='attribute'이지만 "
                    "attribute_name이 지정되지 않았습니다."
                ),
            }

        # ── 재시도 로직: 요소가 나타날 때까지 대기 ──
        locator = page.locator(selector)
        element_found = await self._wait_for_element(
            locator, selector, retry_count, retry_timeout
        )

        if not element_found:
            warning_msg = (
                f"[TextExtract] 셀렉터 '{selector}'에 매치되는 요소를 "
                f"{retry_count}회 재시도({retry_timeout}ms) 후에도 찾지 못했습니다."
            )
            print(warning_msg)
            empty = [] if extract_all else ""
            resolver.context[variable_name] = empty
            return {
                "status": "success",
                "data": empty,
                "count": 0,
                "warning": warning_msg,
            }

        # ── 추출 ──
        try:
            if extract_all:
                data = await self._extract_all(
                    locator, extract_type, attribute_name, clean_text
                )
                count = len(data)
                print(
                    f"[TextExtract] '{selector}' (type={extract_type}) → "
                    f"{count}개 추출됨"
                )
                resolver.context[variable_name] = data
                return {"status": "success", "data": data, "count": count}
            else:
                data = await self._extract_single(
                    locator, extract_type, attribute_name, clean_text
                )
                print(
                    f"[TextExtract] '{selector}' (type={extract_type}) → "
                    f"'{self._preview(data)}'"
                )
                resolver.context[variable_name] = data
                return {"status": "success", "data": data}

        except Exception as e:
            error_msg = (
                f"[TextExtract] 추출 실패 - selector='{selector}', "
                f"extract_type='{extract_type}', "
                f"attribute_name='{attribute_name}': {type(e).__name__}: {e}"
            )
            print(error_msg)
            return {"status": "error", "message": error_msg}

    # ────────────────────────────────────────────
    #  Private helpers
    # ────────────────────────────────────────────

    async def _wait_for_element(
        self, locator, selector: str, retry_count: int, retry_timeout: int
    ) -> bool:
        """셀렉터에 매칭되는 요소가 나타날 때까지 재시도한다."""
        interval = retry_timeout / max(retry_count, 1) / 1000  # ms → seconds
        for attempt in range(1, retry_count + 1):
            count = await locator.count()
            if count > 0:
                if attempt > 1:
                    print(
                        f"[TextExtract] 셀렉터 '{selector}' 발견 "
                        f"(시도 {attempt}/{retry_count}, {count}개 매치)"
                    )
                return True
            if attempt < retry_count:
                print(
                    f"[TextExtract] 셀렉터 '{selector}' 매치 없음 - "
                    f"재시도 {attempt}/{retry_count}, "
                    f"{interval:.1f}초 후 다시 시도..."
                )
                await asyncio.sleep(interval)
        return False

    async def _extract_single(
        self, locator, extract_type: str, attribute_name: str, clean: bool
    ) -> str:
        """첫 번째 매칭 요소에서 값을 추출한다."""
        first = locator.first

        if extract_type == "inner_html":
            raw = await first.inner_html()
        elif extract_type == "attribute":
            raw = await first.get_attribute(attribute_name)
            if raw is None:
                raw = ""
        else:  # "text" (기본)
            raw = await first.inner_text()

        return self._clean(raw) if clean else raw

    async def _extract_all(
        self, locator, extract_type: str, attribute_name: str, clean: bool
    ) -> list:
        """모든 매칭 요소에서 값을 추출한다."""
        count = await locator.count()
        results = []

        for i in range(count):
            el = locator.nth(i)

            if extract_type == "inner_html":
                raw = await el.inner_html()
            elif extract_type == "attribute":
                raw = await el.get_attribute(attribute_name)
                if raw is None:
                    raw = ""
            else:  # "text"
                raw = await el.inner_text()

            value = self._clean(raw) if clean else raw
            if value:  # 빈 문자열 제외
                results.append(value)

        return results

    @staticmethod
    def _clean(text: str) -> str:
        """연속 공백/줄바꿈을 단일 공백으로 치환하고 양쪽 공백을 제거한다."""
        if not text:
            return ""
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def _preview(text: str, max_len: int = 80) -> str:
        """로그용 미리보기 (긴 텍스트 축약)."""
        if not text:
            return "(empty)"
        if len(text) <= max_len:
            return text
        return text[:max_len] + "..."
