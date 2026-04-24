from .base import BaseExecutor


class HoverExecutor(BaseExecutor):
    """
    마우스 호버 실행기.

    - selector: CSS 셀렉터 (호버할 요소)
    - timeout: 요소 대기 타임아웃 (ms, 기본값 30000)
    """

    async def execute(self, page, params, resolver):
        selector = resolver.resolve(params.get("selector"))
        timeout = int(params.get("timeout", 30000))

        if not selector:
            raise Exception("selector 파라미터가 필요합니다")

        print(f"[Hover] '{selector}' 요소에 호버")
        await page.hover(selector, timeout=timeout)

        return {"status": "success", "action": "hover", "selector": selector}
