"""
네이버 메일 작성 페이지 DOM 분석 + 실제 발송 테스트
직접 Playwright를 사용하여 정확한 셀렉터를 찾고 메일을 발송한다.
"""
import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

NAVER_ID = "7wngud"
NAVER_PW = "gudwnrla123!"
RECIPIENT = "curie01@yu.ac.kr"


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, args=["--start-maximized"])
        context = await browser.new_context(
            viewport={"width": 1400, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        )
        page = await context.new_page()

        # ── 1. 네이버 로그인 ──
        print("[1] 네이버 로그인 페이지 이동...")
        await page.goto("https://nid.naver.com/nidlogin.login", wait_until="networkidle")
        await page.wait_for_selector("#id", timeout=10000)

        # 클립보드 방식으로 입력 (봇 감지 우회)
        print("[2] 아이디 입력...")
        await page.click("#id")
        await page.evaluate(f'document.querySelector("#id").value = "{NAVER_ID}"')
        await page.dispatch_event("#id", "input")
        await asyncio.sleep(0.3)

        print("[3] 비밀번호 입력...")
        await page.click("#pw")
        await page.evaluate(f'document.querySelector("#pw").value = "{NAVER_PW}"')
        await page.dispatch_event("#pw", "input")
        await asyncio.sleep(0.3)

        print("[4] 로그인 버튼 클릭...")
        await page.click(".btn_login, #log\\.login")
        await asyncio.sleep(5)

        # 로그인 확인
        current_url = page.url
        print(f"    현재 URL: {current_url}")
        await page.screenshot(path="output/debug_01_after_login.png")
        print("    -> debug_01_after_login.png 저장")

        # ── 2. 메일 작성 페이지 이동 ──
        print("\n[5] 메일 작성 페이지 이동...")
        await page.goto("https://mail.naver.com/write", wait_until="networkidle")
        await asyncio.sleep(3)
        await page.screenshot(path="output/debug_02_compose_page.png")
        print("    -> debug_02_compose_page.png 저장")

        # ── 3. DOM 분석 ──
        print("\n[6] DOM 분석 중...")

        # 모든 input 요소 분석
        inputs_info = await page.evaluate("""() => {
            const inputs = document.querySelectorAll('input');
            const result = [];
            inputs.forEach((inp, i) => {
                result.push({
                    index: i,
                    type: inp.type,
                    name: inp.name,
                    id: inp.id,
                    className: inp.className,
                    placeholder: inp.placeholder,
                    tagName: inp.tagName,
                    rect: inp.getBoundingClientRect(),
                    visible: inp.offsetParent !== null,
                });
            });
            return result;
        }""")

        print(f"\n  === INPUT 요소 ({len(inputs_info)}개) ===")
        for inp in inputs_info:
            if inp["visible"]:
                print(f"  [{inp['index']}] type={inp['type']}, name='{inp['name']}', id='{inp['id']}'")
                print(f"       class='{inp['className'][:80]}'")
                print(f"       placeholder='{inp['placeholder'][:60]}'")
                print(f"       rect: top={inp['rect']['top']:.0f}, left={inp['rect']['left']:.0f}, w={inp['rect']['width']:.0f}, h={inp['rect']['height']:.0f}")

        # 받는사람 관련 요소 찾기
        recipient_info = await page.evaluate("""() => {
            // 다양한 셀렉터 시도
            const selectors = [
                '.chip_input input',
                '.recipient_area input',
                'input[placeholder*="받는"]',
                'input[placeholder*="To"]',
                'input.input_to',
                '[class*="chip"] input',
                '[class*="recipient"] input',
                '.mail_write_to input',
                'input[type="text"]',
            ];
            const results = [];
            for (const s of selectors) {
                const els = document.querySelectorAll(s);
                els.forEach((el, i) => {
                    results.push({
                        selector: s,
                        index: i,
                        tagName: el.tagName,
                        className: el.className,
                        placeholder: el.placeholder || '',
                        id: el.id || '',
                        name: el.name || '',
                        visible: el.offsetParent !== null,
                        rect: el.getBoundingClientRect(),
                    });
                });
            }
            return results;
        }""")

        print(f"\n  === 받는사람 관련 요소 ({len(recipient_info)}개) ===")
        for r in recipient_info:
            if r["visible"]:
                print(f"  selector='{r['selector']}' [{r['index']}]")
                print(f"    class='{r['className'][:80]}'")
                print(f"    placeholder='{r['placeholder'][:60]}'")
                print(f"    rect: top={r['rect']['top']:.0f}, left={r['rect']['left']:.0f}")

        # 제목 관련 요소 찾기
        subject_info = await page.evaluate("""() => {
            const selectors = [
                'input.subject_text',
                'input[name="subject"]',
                'input[placeholder*="제목"]',
                'input[placeholder*="Subject"]',
                '[class*="subject"] input',
                'input[class*="subject"]',
            ];
            const results = [];
            for (const s of selectors) {
                const els = document.querySelectorAll(s);
                els.forEach((el, i) => {
                    results.push({
                        selector: s,
                        index: i,
                        tagName: el.tagName,
                        className: el.className,
                        placeholder: el.placeholder || '',
                        visible: el.offsetParent !== null,
                        rect: el.getBoundingClientRect(),
                    });
                });
            }
            return results;
        }""")

        print(f"\n  === 제목 관련 요소 ({len(subject_info)}개) ===")
        for s in subject_info:
            if s["visible"]:
                print(f"  selector='{s['selector']}' [{s['index']}]")
                print(f"    class='{s['className'][:80]}'")
                print(f"    placeholder='{s['placeholder'][:60]}'")

        # iframe 분석
        iframe_info = await page.evaluate("""() => {
            const iframes = document.querySelectorAll('iframe');
            const results = [];
            iframes.forEach((f, i) => {
                results.push({
                    index: i,
                    id: f.id,
                    className: f.className,
                    src: (f.src || '').substring(0, 100),
                    name: f.name || '',
                    visible: f.offsetParent !== null,
                    rect: f.getBoundingClientRect(),
                });
            });
            return results;
        }""")

        print(f"\n  === IFRAME 요소 ({len(iframe_info)}개) ===")
        for f in iframe_info:
            print(f"  [{f['index']}] id='{f['id']}', name='{f['name']}'")
            print(f"    class='{f['className'][:80]}'")
            print(f"    src='{f['src']}'")
            print(f"    visible={f['visible']}, rect: top={f['rect']['top']:.0f}")

        # ── 4. 실제 메일 작성 시도 ──
        print("\n" + "="*60)
        print("  실제 메일 작성 시도")
        print("="*60)

        # 받는사람 입력 - 여러 방법 시도
        print("\n[7] 받는사람 입력 시도...")

        # 방법 1: chip_input 내 input 직접 클릭 + 타이핑
        try:
            chip_input = page.locator('.chip_input input').first
            if await chip_input.count() > 0:
                print("    chip_input input 발견!")
                await chip_input.click()
                await asyncio.sleep(0.5)
                await chip_input.fill(RECIPIENT)
                await asyncio.sleep(0.3)
                await page.keyboard.press("Tab")
                await asyncio.sleep(1)
                print(f"    -> '{RECIPIENT}' 입력 완료 (chip_input)")
            else:
                raise Exception("chip_input not found")
        except Exception as e1:
            print(f"    chip_input 실패: {e1}")
            # 방법 2: placeholder로 찾기
            try:
                to_input = page.locator('input[placeholder*="받는"]').first
                if await to_input.count() > 0:
                    await to_input.click()
                    await to_input.fill(RECIPIENT)
                    await page.keyboard.press("Tab")
                    print(f"    -> '{RECIPIENT}' 입력 완료 (placeholder)")
                else:
                    raise Exception("placeholder input not found")
            except Exception as e2:
                print(f"    placeholder 실패: {e2}")
                # 방법 3: 첫 번째 visible text input
                try:
                    first_input = page.locator('input[type="text"]:visible').first
                    await first_input.click()
                    await first_input.fill(RECIPIENT)
                    await page.keyboard.press("Tab")
                    print(f"    -> '{RECIPIENT}' 입력 완료 (first visible input)")
                except Exception as e3:
                    print(f"    모든 방법 실패: {e3}")

        await page.screenshot(path="output/debug_03_after_recipient.png")
        print("    -> debug_03_after_recipient.png 저장")

        # 제목 입력
        print("\n[8] 제목 입력 시도...")
        subject_text = "[RPA 테스트] AI 자동화 메일 발송 테스트"

        try:
            # 방법 1: class로 찾기
            subj_input = page.locator('input[class*="subject"]').first
            if await subj_input.count() > 0:
                print("    subject class input 발견!")
                await subj_input.click()
                await subj_input.fill(subject_text)
                print(f"    -> 제목 입력 완료 (class)")
            else:
                raise Exception("subject class not found")
        except Exception as e1:
            print(f"    subject class 실패: {e1}")
            try:
                subj_input = page.locator('input[placeholder*="제목"]').first
                if await subj_input.count() > 0:
                    await subj_input.click()
                    await subj_input.fill(subject_text)
                    print(f"    -> 제목 입력 완료 (placeholder)")
                else:
                    raise Exception("subject placeholder not found")
            except Exception as e2:
                print(f"    subject placeholder 실패: {e2}")
                # 방법 3: 두번째 input 시도
                try:
                    all_visible = page.locator('input[type="text"]:visible')
                    count = await all_visible.count()
                    print(f"    visible text inputs: {count}개")
                    if count >= 2:
                        await all_visible.nth(1).click()
                        await all_visible.nth(1).fill(subject_text)
                        print(f"    -> 제목 입력 완료 (2nd visible input)")
                except Exception as e3:
                    print(f"    모든 방법 실패: {e3}")

        await page.screenshot(path="output/debug_04_after_subject.png")
        print("    -> debug_04_after_subject.png 저장")

        # 본문 입력
        print("\n[9] 본문 입력 시도...")
        body_text = "안녕하세요.\n\n이 메일은 RPA 자동화 시스템의 테스트 메일입니다.\n\n감사합니다.\nRPA System"

        try:
            # iframe 찾기
            iframe_el = page.frame_locator('iframe').first
            # 또는 특정 iframe
            for selector in ['iframe[id*="content"]', '.editor_area iframe', 'iframe.se2_input_wysiwyg', 'iframe']:
                frames = page.locator(selector)
                count = await frames.count()
                if count > 0:
                    print(f"    iframe 발견: {selector} ({count}개)")
                    frame = page.frame_locator(selector).first
                    body_el = frame.locator('body')
                    await body_el.click()
                    await asyncio.sleep(0.3)
                    # fill 대신 keyboard type 사용 (contenteditable body)
                    await page.keyboard.type(body_text, delay=10)
                    print(f"    -> 본문 입력 완료")
                    break
            else:
                print("    iframe을 찾지 못함, 직접 에디터 영역 시도...")
                editor = page.locator('[contenteditable="true"]').first
                if await editor.count() > 0:
                    await editor.click()
                    await page.keyboard.type(body_text, delay=10)
                    print(f"    -> 본문 입력 완료 (contenteditable)")
        except Exception as e:
            print(f"    본문 입력 실패: {e}")

        await page.screenshot(path="output/debug_05_after_body.png")
        print("    -> debug_05_after_body.png 저장")

        # 보내기 버튼
        print("\n[10] 보내기 버튼 분석...")
        send_info = await page.evaluate("""() => {
            const btns = document.querySelectorAll('button, a, [role="button"]');
            const results = [];
            btns.forEach((b, i) => {
                const text = (b.textContent || '').trim();
                if (text.includes('보내기') || text.includes('전송') || text.includes('Send') ||
                    (b.className || '').includes('send') || (b.className || '').includes('btn_send')) {
                    results.push({
                        index: i,
                        tagName: b.tagName,
                        text: text.substring(0, 50),
                        className: (b.className || '').substring(0, 100),
                        id: b.id || '',
                        visible: b.offsetParent !== null,
                        rect: b.getBoundingClientRect(),
                    });
                }
            });
            return results;
        }""")

        print(f"  보내기 관련 버튼 ({len(send_info)}개):")
        for b in send_info:
            print(f"  [{b['index']}] <{b['tagName']}> text='{b['text']}', class='{b['className']}'")
            print(f"    visible={b['visible']}, rect: top={b['rect']['top']:.0f}, left={b['rect']['left']:.0f}")

        # 보내기 클릭
        print("\n[11] 보내기 클릭 시도...")
        try:
            send_btn = page.locator('button:has-text("보내기"), a:has-text("보내기")').first
            if await send_btn.count() > 0:
                await send_btn.click()
                print("    -> 보내기 클릭!")
            else:
                # 텍스트로 찾기
                send_btn = page.get_by_text("보내기", exact=True).first
                await send_btn.click()
                print("    -> 보내기 클릭! (get_by_text)")
        except Exception as e:
            print(f"    보내기 클릭 실패: {e}")

        await asyncio.sleep(5)
        await page.screenshot(path="output/debug_06_after_send.png")
        print("    -> debug_06_after_send.png 저장")

        # 최종 URL 확인
        print(f"\n  최종 URL: {page.url}")

        print("\n[완료] 브라우저를 30초 후 닫습니다...")
        await asyncio.sleep(30)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
