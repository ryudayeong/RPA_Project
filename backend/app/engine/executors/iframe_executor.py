from .base import BaseExecutor


class IframeExecutor(BaseExecutor):
    """
    iframe 전환 실행기.

    - selector: iframe의 CSS 셀렉터
    - action: "enter" (iframe 내부로 진입) / "exit" (메인 프레임으로 복귀)

    iframe에 진입하면 resolver.context에 '__iframe_locator__' 키로
    FrameLocator를 저장하여 후속 작업에서 활용할 수 있도록 합니다.
    """

    async def execute(self, page, params, resolver):
        action = resolver.resolve(params.get("action", "enter")).lower()
        selector = resolver.resolve(params.get("selector", ""))

        if action == "enter":
            if not selector:
                raise Exception("iframe 진입 시 selector 파라미터가 필요합니다")

            print(f"[Iframe] '{selector}' iframe으로 진입")

            # iframe 요소가 존재하는지 확인
            count = await page.locator(selector).count()
            if count == 0:
                raise Exception(f"iframe을 찾을 수 없습니다: {selector}")

            # FrameLocator를 통해 iframe 내부 접근
            frame_locator = page.frame_locator(selector)

            # iframe의 실제 Frame 객체도 가져와서 저장
            element_handle = await page.query_selector(selector)
            if element_handle is None:
                raise Exception(f"iframe 요소를 찾을 수 없습니다: {selector}")

            frame = await element_handle.content_frame()
            if frame is None:
                raise Exception(f"iframe의 content frame을 가져올 수 없습니다: {selector}")

            # 후속 작업에서 사용할 수 있도록 context에 저장
            resolver.context["__iframe_locator__"] = frame_locator
            resolver.context["__iframe_frame__"] = frame
            resolver.context["__iframe_selector__"] = selector

            print(f"[Iframe] iframe 진입 완료: {selector}")
            return {
                "status": "success",
                "action": "enter_iframe",
                "selector": selector,
            }

        elif action == "exit":
            print("[Iframe] 메인 프레임으로 복귀")

            # context에서 iframe 참조 제거
            resolver.context.pop("__iframe_locator__", None)
            resolver.context.pop("__iframe_frame__", None)
            old_selector = resolver.context.pop("__iframe_selector__", None)

            return {
                "status": "success",
                "action": "exit_iframe",
                "previous_selector": old_selector,
            }

        else:
            raise Exception(f"지원하지 않는 action입니다: {action} (enter 또는 exit 사용)")
