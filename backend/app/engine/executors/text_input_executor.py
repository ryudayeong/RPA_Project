from .base import BaseExecutor


class TextInputExecutor(BaseExecutor):
    """
    텍스트 입력 실행기.

    - selector: CSS 셀렉터 (콤마 구분 다중 셀렉터 지원)
    - value: 입력할 값

    page.fill() 실패 시 click + keyboard.type 폴백 제공.
    """

    async def execute(self, page, params, resolver):
        selector = resolver.resolve(params.get("selector"))
        value = resolver.resolve(params.get("value", ""))

        if not selector:
            raise Exception("selector가 비어있습니다")

        # 1차 시도: locator.first.fill() (strict mode 안전)
        try:
            locator = page.locator(selector).first
            await locator.wait_for(state="visible", timeout=15000)
            await locator.fill(value)
            return {"status": "success", "action": "input", "value": value}
        except Exception as fill_err:
            pass

        # 2차 시도: click + keyboard.type (fill 불가능한 요소 대응)
        try:
            locator = page.locator(selector).first
            await locator.click(timeout=10000)
            # 기존 내용 지우고 새로 입력
            await page.keyboard.press("Control+a")
            await page.keyboard.type(value, delay=10)
            return {"status": "success", "action": "input_keyboard", "value": value}
        except Exception as kb_err:
            pass

        # 3차 시도: JavaScript 직접 입력
        try:
            # 콤마 셀렉터의 첫 번째만 사용
            first_sel = selector.split(",")[0].strip()
            safe_sel = first_sel.replace("'", "\\'")
            safe_val = value.replace("'", "\\'").replace("\n", "\\n")
            result = await page.evaluate(f"""
                (() => {{
                    const el = document.querySelector('{safe_sel}');
                    if (!el) return false;
                    el.focus();
                    el.value = '{safe_val}';
                    el.dispatchEvent(new Event('input', {{bubbles: true}}));
                    el.dispatchEvent(new Event('change', {{bubbles: true}}));
                    return true;
                }})()
            """)
            if result:
                return {"status": "success", "action": "input_js", "value": value}
        except Exception:
            pass

        raise Exception(
            f"텍스트 입력 실패 (selector='{selector}'): "
            f"fill, keyboard, JS 모두 실패"
        )
