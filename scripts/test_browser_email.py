"""
브라우저 기반 네이버 메일 발송 테스트 (headless=False)
====================================================

정확한 DOM 셀렉터를 사용하여 네이버 로그인 → 메일 작성 → 발송.
- 받는사람: #recipient_input_element
- 제목: #subject_title
- 본문: .editor_area iframe > body
- 보내기: button.button_write_task
"""

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


NAVER_ID = "7wngud"
NAVER_PW = "gudwnrla123!"
RECIPIENT = "curie01@yu.ac.kr"


async def send_one_email(browser, round_num: int, total: int) -> bool:
    """한 번의 메일 발송을 수행한다."""
    print(f"\n{'='*60}")
    print(f"  Round {round_num}/{total}: 네이버 메일 발송")
    print(f"  발신: {NAVER_ID}@naver.com → 수신: {RECIPIENT}")
    print(f"{'='*60}")

    context = await browser.new_context(
        viewport={"width": 1400, "height": 900},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    )
    page = await context.new_page()

    out_dir = f"output/email_test_round_{round_num}"
    os.makedirs(out_dir, exist_ok=True)

    try:
        # ── 1. 네이버 로그인 ──
        print(f"  [1] 네이버 로그인...")
        await page.goto("https://nid.naver.com/nidlogin.login", wait_until="networkidle")
        await page.wait_for_selector("#id", timeout=10000)

        await page.click("#id")
        await page.evaluate(f'document.querySelector("#id").value = "{NAVER_ID}"')
        await page.dispatch_event("#id", "input")
        await asyncio.sleep(0.3)

        await page.click("#pw")
        await page.evaluate(f'document.querySelector("#pw").value = "{NAVER_PW}"')
        await page.dispatch_event("#pw", "input")
        await asyncio.sleep(0.3)

        await page.click(".btn_login, #log\\.login")
        await asyncio.sleep(5)

        print(f"      URL: {page.url}")
        if "nid.naver.com" in page.url:
            print("      [-] 로그인 실패 또는 보안 확인 필요")
            await page.screenshot(path=f"{out_dir}/login_failed.png")
            return False
        print("      [+] 로그인 성공")

        # ── 2. 메일 작성 페이지 이동 ──
        print(f"  [2] 메일 작성 페이지...")
        await page.goto("https://mail.naver.com/write", wait_until="networkidle")
        await asyncio.sleep(3)

        # ── 3. 받는사람 입력 ──
        print(f"  [3] 받는사람 입력: {RECIPIENT}")
        recipient_input = page.locator("#recipient_input_element")
        await recipient_input.wait_for(state="visible", timeout=10000)
        await recipient_input.click()
        await asyncio.sleep(0.3)

        # fill 대신 type으로 한 글자씩 입력 (봇 감지 우회)
        await recipient_input.fill("")
        await page.keyboard.type(RECIPIENT, delay=30)
        await asyncio.sleep(0.5)

        # Enter로 수신자 확정 (칩으로 변환)
        await page.keyboard.press("Enter")
        await asyncio.sleep(1)

        # 검색 드롭다운이 열렸으면 Escape로 닫기
        await page.keyboard.press("Escape")
        await asyncio.sleep(0.5)

        # 받는사람이 제대로 들어갔는지 확인
        recipient_chips = await page.evaluate("""() => {
            const chips = document.querySelectorAll('.recipient_area .chip, .chip_recipient, [class*="chip"]');
            return Array.from(chips).map(c => c.textContent.trim()).filter(t => t.includes('@'));
        }""")
        print(f"      칩 확인: {recipient_chips}")

        await page.screenshot(path=f"{out_dir}/step3_recipient.png")

        # ── 4. 제목 입력 ──
        now_str = datetime.now().strftime('%H:%M:%S')
        subject_text = f"[RPA 자동화 테스트 {round_num}/{total}] AI 메일 발송 - {now_str}"
        print(f"  [4] 제목 입력: {subject_text}")

        subject_input = page.locator("#subject_title")
        await subject_input.wait_for(state="visible", timeout=10000)
        await subject_input.click()
        await asyncio.sleep(0.3)
        await subject_input.fill(subject_text)
        await asyncio.sleep(0.5)

        await page.screenshot(path=f"{out_dir}/step4_subject.png")

        # ── 5. 본문 입력 (iframe 안) ──
        body_text = (
            f"안녕하세요.\n\n"
            f"이 메일은 RPA 자동화 시스템의 브라우저 기반 메일 발송 테스트입니다.\n\n"
            f"테스트 라운드: {round_num}/{total}\n"
            f"발송 시각: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"발송 방식: Playwright 브라우저 자동화 (headless=False)\n\n"
            f"감사합니다.\nRPA System"
        )
        print(f"  [5] 본문 입력...")

        # .editor_area iframe 안의 body에 입력
        editor_iframe = page.frame_locator(".editor_area iframe")
        body_el = editor_iframe.locator("body")
        await body_el.click()
        await asyncio.sleep(0.3)
        await page.keyboard.type(body_text, delay=5)
        await asyncio.sleep(0.5)

        await page.screenshot(path=f"{out_dir}/step5_body.png")

        # ── 6. 발송 전 최종 확인 스크린샷 ──
        print(f"  [6] 발송 전 최종 확인...")
        await page.screenshot(path=f"{out_dir}/before_send.png")

        # ── 7. 보내기 버튼 클릭 ──
        print(f"  [7] 보내기 클릭...")
        send_btn = page.locator("button.button_write_task")
        await send_btn.wait_for(state="visible", timeout=5000)
        await send_btn.click()
        await asyncio.sleep(3)

        # 오류 팝업 확인
        error_popup = await page.evaluate("""() => {
            const dialogs = document.querySelectorAll('.layer_alert, .modal, [class*="alert"], [role="dialog"]');
            for (const d of dialogs) {
                if (d.offsetParent !== null) {
                    return d.textContent.trim().substring(0, 200);
                }
            }
            return null;
        }""")

        if error_popup:
            print(f"      [-] 오류 팝업: {error_popup}")

            # 혹시 "받는사람이 지정되지 않았습니다" 오류면 → 직접 JS로 받는사람 세팅 후 재시도
            if "받는사람" in error_popup or "recipient" in error_popup.lower():
                print("      [!] 받는사람 재입력 시도...")
                # 확인 버튼 클릭
                confirm_btn = page.locator('button:has-text("확인")')
                if await confirm_btn.count() > 0:
                    await confirm_btn.click()
                    await asyncio.sleep(1)

                # 받는사람 필드를 다시 클릭하고 입력
                await recipient_input.click()
                await asyncio.sleep(0.3)
                await recipient_input.fill(RECIPIENT)
                await asyncio.sleep(0.3)
                await page.keyboard.press("Enter")
                await asyncio.sleep(1)
                await page.keyboard.press("Escape")
                await asyncio.sleep(0.5)

                # 다시 보내기
                print("      [!] 재발송 시도...")
                await send_btn.click()
                await asyncio.sleep(3)

                error_popup2 = await page.evaluate("""() => {
                    const dialogs = document.querySelectorAll('.layer_alert, .modal, [class*="alert"], [role="dialog"]');
                    for (const d of dialogs) {
                        if (d.offsetParent !== null) return d.textContent.trim().substring(0, 200);
                    }
                    return null;
                }""")

                if error_popup2:
                    print(f"      [-] 재시도 후에도 오류: {error_popup2}")
                    await page.screenshot(path=f"{out_dir}/send_failed.png")
                    return False

        # 발송 완료 확인 - URL이 바뀌거나 "발송 완료" 메시지 표시
        await asyncio.sleep(3)
        final_url = page.url
        print(f"      최종 URL: {final_url}")

        await page.screenshot(path=f"{out_dir}/after_send.png")

        # 성공 여부 판단
        # - 작성 페이지에서 벗어났거나
        # - "메일을 발송했습니다" 메시지가 있으면 성공
        success_msg = await page.evaluate("""() => {
            const body = document.body.textContent;
            if (body.includes('발송') && body.includes('완료')) return '발송 완료';
            if (body.includes('보냈습니다') || body.includes('발송했습니다')) return '발송 완료';
            return null;
        }""")

        is_write_page = "/write" in final_url or "/v2/new" in final_url
        if not is_write_page or success_msg:
            print(f"  [+] PASS: Round {round_num} - 메일 발송 성공!")
            return True
        else:
            # 작성 페이지에 그대로 있는데 오류 팝업도 없으면 → 한번 더 체크
            # "제목이 없습니다" 같은 확인 다이얼로그가 있을 수 있음
            confirm_dialog = page.locator('button:has-text("확인"), button:has-text("보내기")')
            count = await confirm_dialog.count()
            if count > 0:
                # "제목 없이 보내시겠습니까?" 같은 다이얼로그 → 확인 클릭
                for i in range(count):
                    btn = confirm_dialog.nth(i)
                    txt = await btn.text_content()
                    if "확인" in txt:
                        await btn.click()
                        await asyncio.sleep(3)
                        break

                final_url2 = page.url
                await page.screenshot(path=f"{out_dir}/after_confirm.png")
                if "/write" not in final_url2:
                    print(f"  [+] PASS: Round {round_num} - 메일 발송 성공! (확인 후)")
                    return True

            print(f"  [-] FAIL: Round {round_num} - 여전히 작성 페이지")
            return False

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"  [-] FAIL: {e}")
        try:
            await page.screenshot(path=f"{out_dir}/error.png")
        except:
            pass
        return False
    finally:
        await context.close()


async def main():
    from playwright.async_api import async_playwright

    total_rounds = 3

    print("\n" + "=" * 60)
    print("  브라우저 기반 네이버 메일 발송 테스트")
    print(f"  시작: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=["--start-maximized"],
        )

        results = []
        for r in range(1, total_rounds + 1):
            ok = await send_one_email(browser, r, total_rounds)
            results.append(ok)
            if r < total_rounds and ok:
                print(f"\n  (다음 라운드 대기 5초...)")
                await asyncio.sleep(5)
            elif not ok:
                print(f"\n  Round {r} 실패.")
                # 실패해도 계속 시도
                if r < total_rounds:
                    print(f"  다음 라운드 계속 진행...")
                    await asyncio.sleep(3)

        await browser.close()

    print(f"\n{'='*60}")
    print(f"  최종 결과: {sum(results)}/{total_rounds} 성공")
    for i, ok in enumerate(results, 1):
        print(f"    Round {i}: {'PASS' if ok else 'FAIL'}")
    print(f"  완료: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")


if __name__ == "__main__":
    asyncio.run(main())
