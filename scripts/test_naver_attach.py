"""네이버 메일 첨부파일 DOM 분석 스크립트"""
import asyncio, os
os.environ["DISPLAY"] = ":99"
from playwright.async_api import async_playwright

async def test():
    pw = await async_playwright().start()
    browser = await pw.chromium.launch(headless=False, args=["--no-sandbox", "--disable-dev-shm-usage"])
    page = await browser.new_page()

    # 네이버 로그인
    await page.goto("https://nid.naver.com/nidlogin.login")
    await page.fill("#id", "7wngud")
    await page.fill("#pw", "gudwnrla123!")
    await page.click(".btn_login")
    await page.wait_for_timeout(3000)

    # 메일 작성 페이지
    await page.goto("https://mail.naver.com/write")
    await page.wait_for_timeout(3000)

    # file input 요소 찾기
    file_inputs = await page.query_selector_all("input[type='file']")
    print(f"Found {len(file_inputs)} file inputs")
    for i, fi in enumerate(file_inputs):
        attrs = await fi.evaluate("""el => {
            return JSON.stringify({
                id: el.id,
                name: el.name,
                cls: el.className.substring(0, 60),
                accept: el.accept,
                display: getComputedStyle(el).display,
                parent: el.parentElement ? el.parentElement.className.substring(0, 40) : ''
            });
        }""")
        print(f"  [{i}] {attrs}")

    # 첨부 관련 요소 분석
    selectors_to_try = [
        "input[type='file']",
        "[class*='attach']",
        "[class*='file']",
        "button[title]",
        "[data-attach-type]",
    ]
    for sel in selectors_to_try:
        els = await page.query_selector_all(sel)
        if els:
            print(f"\nSelector '{sel}' -> {len(els)} elements")
            for j, el in enumerate(els[:3]):
                info = await el.evaluate("""el => {
                    return el.tagName + ' id=' + el.id + ' class=' + el.className.substring(0,50);
                }""")
                print(f"  [{j}] {info}")

    # set_input_files 테스트
    print("\n=== set_input_files 테스트 ===")
    test_file = "/app/uploads/agent/"
    # 업로드 디렉토리 확인
    if os.path.isdir(test_file):
        for d in os.listdir(test_file):
            subdir = os.path.join(test_file, d)
            if os.path.isdir(subdir):
                for f in os.listdir(subdir):
                    fpath = os.path.join(subdir, f)
                    if os.path.isfile(fpath):
                        print(f"Test file: {fpath}")
                        try:
                            fi = await page.query_selector("input[type='file']")
                            if fi:
                                await fi.set_input_files(fpath)
                                print("set_input_files SUCCESS!")
                                await page.wait_for_timeout(3000)
                                # 첨부파일 표시 확인
                                attach_area = await page.query_selector("[class*='attach_list'], [class*='file_list'], [class*='attached']")
                                if attach_area:
                                    text = await attach_area.inner_text()
                                    print(f"Attached area text: {text[:100]}")
                                else:
                                    print("No attach list found after upload")
                            else:
                                print("No file input found!")
                        except Exception as e:
                            print(f"set_input_files FAILED: {e}")
                        break
                break

    await browser.close()
    await pw.stop()

asyncio.run(test())
