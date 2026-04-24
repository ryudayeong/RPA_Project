from .base import BaseExecutor


class TabManageExecutor(BaseExecutor):
    """
    탭(페이지) 관리 실행기.

    브라우저 컨텍스트 내에서 탭(페이지)을 생성, 닫기, 전환합니다.

    - action: "new" (새 탭 열기) / "close" (현재 탭 닫기) / "switch" (탭 전환)
    - url: 새 탭에서 열 URL (action="new" 시 사용)
    - index: 전환할 탭 인덱스 (action="switch" 시 사용, 0부터 시작)
    - wait_until: 페이지 로드 대기 조건 (기본값 "domcontentloaded")
    """

    async def execute(self, page, params, resolver):
        action = resolver.resolve(params.get("action", "")).lower()
        context = page.context

        if not action:
            raise Exception("action 파라미터가 필요합니다 (new, close, switch)")

        if action == "new":
            url = resolver.resolve(params.get("url", ""))
            wait_until = params.get("wait_until", "domcontentloaded")

            print(f"[TabManage] 새 탭 생성{': ' + url if url else ''}")
            new_page = await context.new_page()

            if url:
                await new_page.goto(url, wait_until=wait_until)
                print(f"[TabManage] 새 탭에서 '{url}' 로드 완료")

            # 새 탭의 인덱스 정보
            pages = context.pages
            new_index = len(pages) - 1

            return {
                "status": "success",
                "action": "new_tab",
                "url": url or "about:blank",
                "tab_index": new_index,
                "total_tabs": len(pages),
            }

        elif action == "close":
            pages = context.pages
            current_url = page.url

            if len(pages) <= 1:
                raise Exception("마지막 탭은 닫을 수 없습니다")

            print(f"[TabManage] 현재 탭 닫기: {current_url}")
            await page.close()

            # 남은 탭 중 마지막 탭을 활성화
            remaining_pages = context.pages
            if remaining_pages:
                active_page = remaining_pages[-1]
                await active_page.bring_to_front()

            return {
                "status": "success",
                "action": "close_tab",
                "closed_url": current_url,
                "remaining_tabs": len(remaining_pages) if remaining_pages else 0,
            }

        elif action == "switch":
            index = params.get("index")
            if index is None:
                raise Exception("switch action에는 index 파라미터가 필요합니다")

            index = int(index)
            pages = context.pages

            if index < 0 or index >= len(pages):
                raise Exception(
                    f"유효하지 않은 탭 인덱스입니다: {index} "
                    f"(사용 가능: 0 ~ {len(pages) - 1})"
                )

            target_page = pages[index]
            await target_page.bring_to_front()

            print(f"[TabManage] 탭 #{index}로 전환: {target_page.url}")

            return {
                "status": "success",
                "action": "switch_tab",
                "tab_index": index,
                "url": target_page.url,
                "total_tabs": len(pages),
            }

        else:
            raise Exception(f"지원하지 않는 action입니다: {action} (new, close, switch 사용)")
