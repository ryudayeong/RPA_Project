from .base import BaseExecutor


class ElementExistsExecutor(BaseExecutor):
    """
    요소 존재 여부 확인 실행기.

    CSS 셀렉터로 지정된 요소가 페이지에 존재하는지 확인하고,
    결과(True/False)를 변수에 저장합니다.

    - selector: CSS 셀렉터
    - variable_name: 결과를 저장할 변수명 (기본값 "element_exists")
    - timeout: 요소 대기 타임아웃 (ms, 기본값 5000)
    - wait: True이면 timeout 동안 요소가 나타나길 대기 (기본값 False)
    """

    async def execute(self, page, params, resolver):
        selector = resolver.resolve(params.get("selector", ""))
        variable_name = params.get("variable_name", "element_exists")
        timeout = int(params.get("timeout", 5000))
        wait = str(params.get("wait", "false")).lower() in ("true", "1", "yes")

        if not selector:
            raise Exception("selector 파라미터가 필요합니다")

        print(f"[ElementExists] '{selector}' 요소 존재 여부 확인")

        exists = False

        if wait:
            # timeout 동안 요소가 나타나길 대기
            try:
                await page.wait_for_selector(selector, timeout=timeout)
                exists = True
                print(f"[ElementExists] '{selector}' 요소 발견 (대기 후)")
            except Exception:
                exists = False
                print(f"[ElementExists] '{selector}' 요소 미발견 ({timeout}ms 대기 후)")
        else:
            # 즉시 존재 여부 확인
            try:
                count = await page.locator(selector).count()
                exists = count > 0
                if exists:
                    print(f"[ElementExists] '{selector}' 요소 발견 ({count}개)")
                else:
                    print(f"[ElementExists] '{selector}' 요소 미발견")
            except Exception as e:
                exists = False
                print(f"[ElementExists] 요소 확인 오류: {e}")

        resolver.context[variable_name] = exists

        return {
            "status": "success",
            "action": "element_exists",
            "selector": selector,
            "exists": exists,
            "variable_name": variable_name,
        }
