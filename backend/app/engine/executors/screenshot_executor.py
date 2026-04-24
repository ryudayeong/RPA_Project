"""
스크린샷 실행기 (Enterprise Edition)

기능:
- 전체 페이지 또는 뷰포트 캡처
- 특정 요소만 캡처 (selector 지정)
- 파일 크기 반환
- full_page 옵션
- quality 옵션 (JPEG)
"""

import os
import uuid
from .base import BaseExecutor


class ScreenshotExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        file_name = resolver.resolve(params.get("fileName", f"{uuid.uuid4()}.png"))
        selector = resolver.resolve(params.get("selector", ""))
        full_page = str(params.get("full_page", "false")).lower() in ("true", "1")
        quality = params.get("quality")  # JPEG only (1-100)

        # 파일 확장자 확인
        if not file_name.lower().endswith((".png", ".jpg", ".jpeg")):
            file_name += ".png"

        # 실행별 output 경로 사용
        output_path = resolver.context.get("__output_path__", "")
        save_dir = output_path if output_path else "screenshots"
        os.makedirs(save_dir, exist_ok=True)
        path = os.path.join(save_dir, file_name)

        screenshot_opts = {"path": path}

        # JPEG quality
        if quality and file_name.lower().endswith((".jpg", ".jpeg")):
            screenshot_opts["quality"] = int(quality)
            screenshot_opts["type"] = "jpeg"

        if selector:
            # 특정 요소만 캡처
            try:
                locator = page.locator(selector).first
                await locator.wait_for(state="visible", timeout=10000)
                await locator.screenshot(**screenshot_opts)
            except Exception:
                # 요소 캡처 실패 시 전체 페이지 대체
                await page.screenshot(path=path, full_page=full_page)
        else:
            screenshot_opts["full_page"] = full_page
            await page.screenshot(**screenshot_opts)

        # 파일 크기 확인
        file_size = os.path.getsize(path) if os.path.exists(path) else 0

        return {
            "status": "success",
            "file_path": path,
            "file_size": file_size,
            "full_page": full_page,
            "element": selector or "viewport",
        }
