from .base import BaseExecutor


class ScrollExecutor(BaseExecutor):
    """
    스크롤 실행기.

    - direction: "up" / "down" / "top" / "bottom" (기본값 "down")
    - amount: 스크롤할 픽셀 수 (기본값 300, direction이 up/down일 때 사용)
    - selector: CSS 셀렉터 (지정 시 해당 요소가 보이도록 스크롤)
    """

    async def execute(self, page, params, resolver):
        selector = resolver.resolve(params.get("selector", ""))
        direction = resolver.resolve(params.get("direction", "down"))
        amount = int(params.get("amount", 300))

        # 특정 요소로 스크롤
        if selector:
            print(f"[Scroll] '{selector}' 요소가 보이도록 스크롤")
            await page.locator(selector).scroll_into_view_if_needed()
            return {
                "status": "success",
                "action": "scroll_into_view",
                "selector": selector,
            }

        # 방향 기반 스크롤
        direction = direction.lower()

        if direction == "top":
            print("[Scroll] 페이지 최상단으로 스크롤")
            await page.evaluate("window.scrollTo(0, 0)")
            return {"status": "success", "action": "scroll", "direction": "top"}

        elif direction == "bottom":
            print("[Scroll] 페이지 최하단으로 스크롤")
            await page.evaluate(
                "window.scrollTo(0, document.body.scrollHeight)"
            )
            return {"status": "success", "action": "scroll", "direction": "bottom"}

        elif direction == "up":
            print(f"[Scroll] 위로 {amount}px 스크롤")
            await page.evaluate(f"window.scrollBy(0, -{amount})")
            return {
                "status": "success",
                "action": "scroll",
                "direction": "up",
                "amount": amount,
            }

        else:  # down (기본값)
            print(f"[Scroll] 아래로 {amount}px 스크롤")
            await page.evaluate(f"window.scrollBy(0, {amount})")
            return {
                "status": "success",
                "action": "scroll",
                "direction": "down",
                "amount": amount,
            }
