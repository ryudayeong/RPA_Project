import asyncio
from .base import BaseExecutor


class URLNavigateExecutor(BaseExecutor):
    """
    URL 이동 실행기.

    봇 탐지 챌린지(Akamai 등) 자동 대기:
      1. 페이지 이동 후 body 크기를 확인
      2. 5KB 미만이면 챌린지 페이지로 판단
      3. 최대 30초까지 반복 체크하며 챌린지 통과 + 리로드 대기
      4. 리로드 후 networkidle까지 대기하여 콘텐츠 완전 로드 보장
    """

    # 챌린지 페이지 최소 크기 기준 (bytes)
    CHALLENGE_THRESHOLD = 5000
    # 콘텐츠 로드 완료 기준
    CONTENT_THRESHOLD = 10000
    # 챌린지 대기 최대 시간 (초)
    CHALLENGE_MAX_WAIT = 30

    async def execute(self, page, params, resolver):
        url = resolver.resolve(params.get("url"))
        wait_until = params.get("wait_until", "domcontentloaded")
        timeout = int(params.get("timeout", 60000))

        await page.goto(url, wait_until=wait_until, timeout=timeout)

        # networkidle 대기 (타임아웃 무시)
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass

        # 봇 챌린지 감지 및 대기
        await self._wait_for_challenge(page)

        return {"status": "success", "action": "navigate", "url": url}

    async def _wait_for_challenge(self, page):
        """봇 탐지 챌린지(Akamai 등)가 통과될 때까지 대기."""
        try:
            body_len = await page.evaluate("document.body.innerHTML.length")
        except Exception:
            await asyncio.sleep(2)
            return

        if body_len >= self.CHALLENGE_THRESHOLD:
            return  # 정상 페이지

        print(f"[URLNavigate] 봇 챌린지 감지 (body={body_len}), 자동 대기 시작...")

        elapsed = 0
        interval = 2  # 2초마다 체크

        while elapsed < self.CHALLENGE_MAX_WAIT:
            await asyncio.sleep(interval)
            elapsed += interval

            try:
                body_len = await page.evaluate("document.body.innerHTML.length")
                if body_len >= self.CONTENT_THRESHOLD:
                    print(f"[URLNavigate] 콘텐츠 로드 확인 (body={body_len}, {elapsed}초 경과)")
                    return
            except Exception:
                # 페이지 리로드로 인한 execution context 파괴
                # = 챌린지 통과 후 리다이렉트 중
                print(f"[URLNavigate] 페이지 리로드 감지 ({elapsed}초 경과), 로딩 대기...")
                try:
                    await page.wait_for_load_state("domcontentloaded", timeout=20000)
                except Exception:
                    pass

                # 리로드 후 networkidle까지 대기
                try:
                    await page.wait_for_load_state("networkidle", timeout=20000)
                except Exception:
                    pass

                # 추가 렌더링 대기
                await asyncio.sleep(3)

                # 최종 확인
                try:
                    final_len = await page.evaluate("document.body.innerHTML.length")
                    print(f"[URLNavigate] 리로드 후 콘텐츠 크기: {final_len}")
                except Exception:
                    pass

                return

        print(f"[URLNavigate] 챌린지 대기 타임아웃 ({self.CHALLENGE_MAX_WAIT}초)")
