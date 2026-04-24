"""
클릭 실행기 (Enterprise Edition)

기능:
- 요소가 나타날 때까지 대기 (wait_for_selector)
- 요소가 보이고 활성화될 때까지 대기
- 클릭 실패 시 자동 재시도 (scroll into view + force click)
- double_click, right_click 지원
- 클릭 전/후 딜레이 옵션
- 클릭 대상 정보 반환 (태그, 텍스트 미리보기)
"""

import asyncio
from .base import BaseExecutor


class ClickExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        selector = resolver.resolve(params.get("selector", ""))
        if not selector:
            return {"status": "error", "message": "selector가 비어있습니다"}

        click_type = params.get("click_type", "click")  # click, dblclick, right
        timeout = int(params.get("timeout", 30000))
        delay_before = int(params.get("delay_before", 0))
        delay_after = int(params.get("delay_after", 0))
        force = str(params.get("force", "false")).lower() in ("true", "1")

        # 클릭 전 딜레이
        if delay_before > 0:
            await asyncio.sleep(delay_before / 1000)

        # 1차 시도: 정상 클릭
        try:
            locator = page.locator(selector).first
            await locator.wait_for(state="visible", timeout=timeout)

            # 요소 정보 수집
            tag_name = await locator.evaluate("el => el.tagName.toLowerCase()") or "unknown"
            text_preview = ""
            try:
                text = await locator.inner_text()
                text_preview = text.strip()[:50] if text else ""
            except Exception:
                pass

            if click_type == "dblclick":
                await locator.dblclick(timeout=timeout, force=force)
            elif click_type == "right":
                await locator.click(button="right", timeout=timeout, force=force)
            else:
                await locator.click(timeout=timeout, force=force)

            if delay_after > 0:
                await asyncio.sleep(delay_after / 1000)

            return {
                "status": "success",
                "action": click_type,
                "selector": selector,
                "element": f"<{tag_name}>" + (f" '{text_preview}'" if text_preview else ""),
            }

        except Exception as first_error:
            # 2차 시도: scroll into view + force click
            try:
                locator = page.locator(selector).first
                await locator.scroll_into_view_if_needed(timeout=5000)
                await asyncio.sleep(0.3)

                if click_type == "dblclick":
                    await locator.dblclick(timeout=10000, force=True)
                elif click_type == "right":
                    await locator.click(button="right", timeout=10000, force=True)
                else:
                    await locator.click(timeout=10000, force=True)

                if delay_after > 0:
                    await asyncio.sleep(delay_after / 1000)

                return {
                    "status": "success",
                    "action": click_type,
                    "selector": selector,
                    "retry": "scroll_into_view + force_click",
                }

            except Exception as second_error:
                # 3차 시도: JavaScript 직접 클릭
                try:
                    clicked = await page.evaluate(f"""
                        (() => {{
                            const el = document.querySelector('{selector.replace("'", "\\'")}');
                            if (el) {{ el.click(); return true; }}
                            return false;
                        }})()
                    """)

                    if clicked:
                        if delay_after > 0:
                            await asyncio.sleep(delay_after / 1000)
                        return {
                            "status": "success",
                            "action": click_type,
                            "selector": selector,
                            "retry": "javascript_click",
                        }
                except Exception:
                    pass

                # 모든 시도 실패
                raise Exception(
                    f"클릭 실패 (selector='{selector}'): "
                    f"1차={first_error}, 2차={second_error}"
                )
