"""
대기 실행기 (Enterprise Edition)

지원 모드:
- 시간 대기: ms 파라미터로 밀리초 지정
- 요소 대기: selector로 CSS 선택자 대기 (visible/attached/hidden)
- 네트워크 유휴 대기: wait_for="networkidle"
- URL 변경 대기: wait_for="url_change"
- 텍스트 출현 대기: wait_for="text", text="특정텍스트"
"""

import asyncio
from .base import BaseExecutor


class WaitExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        selector = resolver.resolve(params.get("selector", ""))
        ms = params.get("ms")
        wait_for = params.get("wait_for", "")  # networkidle, url_change, text
        timeout = int(params.get("timeout", 30000))

        # 1) 특수 대기 모드
        if wait_for == "networkidle":
            try:
                await page.wait_for_load_state("networkidle", timeout=timeout)
                return {"status": "success", "waited_for": "networkidle"}
            except Exception:
                return {"status": "success", "waited_for": "networkidle", "warning": "타임아웃 (계속 진행)"}

        if wait_for == "url_change":
            current_url = page.url
            elapsed = 0
            interval = 0.5
            max_wait = timeout / 1000
            while elapsed < max_wait:
                await asyncio.sleep(interval)
                elapsed += interval
                if page.url != current_url:
                    return {
                        "status": "success",
                        "waited_for": "url_change",
                        "old_url": current_url,
                        "new_url": page.url,
                        "waited_ms": int(elapsed * 1000),
                    }
            return {
                "status": "success",
                "waited_for": "url_change",
                "warning": f"URL 변경 없음 ({max_wait}s 대기)",
            }

        if wait_for == "text":
            target_text = resolver.resolve(params.get("text", ""))
            if target_text:
                try:
                    await page.locator(f"text={target_text}").first.wait_for(
                        state="visible", timeout=timeout
                    )
                    return {"status": "success", "waited_for": "text", "text": target_text}
                except Exception:
                    return {
                        "status": "success",
                        "waited_for": "text",
                        "warning": f"텍스트 '{target_text[:30]}' 미발견 (타임아웃)",
                    }

        # 2) 셀렉터 대기
        if selector:
            state = params.get("state", "visible")  # visible, attached, hidden
            try:
                await page.locator(selector).first.wait_for(state=state, timeout=timeout)
                count = await page.locator(selector).count()
                return {
                    "status": "success",
                    "waited_for": selector,
                    "state": state,
                    "matched_count": count,
                }
            except Exception as e:
                return {
                    "status": "success",
                    "waited_for": selector,
                    "warning": f"요소 대기 타임아웃: {str(e)[:100]}",
                }

        # 3) 시간 대기 (기본)
        wait_ms = int(ms) if ms else 1000
        await asyncio.sleep(wait_ms / 1000)
        return {"status": "success", "waited_ms": wait_ms}
