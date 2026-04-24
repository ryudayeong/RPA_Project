import logging
import os
import glob as _glob

from .base import BaseExecutor

logger = logging.getLogger("rpa.engine")


class FileUploadExecutor(BaseExecutor):
    """
    파일 업로드 실행기 — 안전한 다단계 전략:
    1. triggerSelector → expect_file_chooser (네이티브 다이얼로그)
    2. 자동 탐색 → expect_file_chooser
    3. 이미 열린 패널의 file input → set_input_files (전략 1,2 클릭 후 활용)
    4. 버튼 클릭 → file input 출현 → set_input_files (커스텀 UI 대응)
    5. 직접 set_input_files (최후 수단)
    """

    # 첨부 버튼 자동 탐지용 셀렉터 (우선순위 순, 네이버 특화 → 범용)
    _TRIGGER_SELECTORS = [
        # 네이버 메일 특화
        "[title*='첨부']",
        "[aria-label*='첨부']",
        "a.attach_file_btn",
        "#file_attach_area a",
        ".btn_attach",
        # 범용 웹메일
        "[aria-label*='Attach']",
        "[title*='Attach']",
        "button[class*='attach']",
        "[class*='attach'] button",
        "[class*='attach'] a",
        "button[class*='file']",
        "[class*='file'] button",
        ".btn_file",
        "a[class*='attach']",
        "label[class*='attach']",
        "button[class*='Attach']",
        "[class*='Attach'] button",
    ]

    async def execute(self, page, params, resolver):
        selector = resolver.resolve(params.get("selector", "input[type='file']"))
        trigger_selector = resolver.resolve(params.get("triggerSelector", ""))
        raw_file_path = params.get("filePath", "")
        file_path = resolver.resolve(raw_file_path)

        logger.info(f"[FileUpload] file='{file_path}' selector='{selector}' trigger='{trigger_selector}'")

        # ── 파일 경로 해석 ──
        if not os.path.isfile(file_path):
            resolved_path = self._find_uploaded_file(file_path, resolver)
            if resolved_path:
                logger.info(f"[FileUpload] 폴백 경로: '{resolved_path}'")
                file_path = resolved_path
            else:
                logger.error(f"[FileUpload] 파일 없음: '{file_path}'")
                return {"status": "error", "message": f"파일 없음: {file_path}"}

        # ── 트리거 후보 수집 (한 번만) ──
        visible_triggers = await self._collect_visible_triggers(page, trigger_selector)
        logger.info(f"[FileUpload] 트리거 후보 {len(visible_triggers)}개: {visible_triggers}")

        # ═══ 전략 1: expect_file_chooser + 첫 번째 트리거 클릭 ═══
        # 네이티브 파일 다이얼로그를 사용하는 사이트용
        # 최대 1개만 시도 (클릭이 페이지 상태를 변경할 수 있으므로)
        clicked_trigger = None
        if visible_triggers:
            trigger = visible_triggers[0]
            logger.info(f"[FileUpload] 전략1: file_chooser '{trigger}'")
            result = await self._upload_via_file_chooser(page, trigger, file_path)
            if result:
                return result
            clicked_trigger = trigger
            # ※ Escape 사용 금지! 네이버 메일 작성 창이 닫힐 수 있음

        # ═══ 전략 2: 전략1 클릭으로 열린 패널에서 file input 탐색 ═══
        # 전략1에서 첨부 버튼을 클릭했으나 네이티브 다이얼로그가 아닌 경우
        # → 커스텀 UI 패널이 열렸을 수 있고, 그 안에 file input이 있을 수 있음
        if clicked_trigger:
            logger.info("[FileUpload] 전략2: 클릭 후 file input 탐색")
            await page.wait_for_timeout(1000)  # 패널 로딩 대기
            result = await self._try_set_input_files_all(page, file_path)
            if result:
                return result

        # ═══ 전략 3: 나머지 트리거로 클릭 → file input 탐색 ═══
        for i, trigger in enumerate(visible_triggers[1:], 1):
            logger.info(f"[FileUpload] 전략3 시도 [{i}]: '{trigger}'")
            result = await self._upload_via_click_then_input(page, trigger, file_path)
            if result:
                return result
            if i >= 2:
                break

        # ═══ 전략 4: JavaScript로 모든 file input 탐색 ═══
        logger.info("[FileUpload] 전략4: JS file input 전체 탐색")
        result = await self._try_set_input_files_all(page, file_path)
        if result:
            return result

        # ═══ 전략 5: CSS selector로 직접 set_input_files ═══
        logger.info(f"[FileUpload] 전략5: 직접 set_input_files ('{selector}')")
        result = await self._upload_via_direct_input(page, selector, file_path)
        if result:
            return result

        # ═══ 모든 전략 실패 ═══
        logger.error(f"[FileUpload] 모든 전략 실패! file='{os.path.basename(file_path)}'")
        return {"status": "error", "message": f"파일 업로드 실패: {os.path.basename(file_path)}"}

    # ─────────────────────────────────────────
    # 트리거 후보 수집
    # ─────────────────────────────────────────

    async def _collect_visible_triggers(self, page, explicit_trigger):
        """페이지에서 보이는 첨부 트리거 버튼들을 수집"""
        triggers = []

        # 1. 명시적 triggerSelector
        if explicit_trigger:
            if await self._is_element_visible(page, explicit_trigger):
                triggers.append(explicit_trigger)

        # 2. 사전 정의 셀렉터
        for sel in self._TRIGGER_SELECTORS:
            if sel in triggers:
                continue
            if await self._is_element_visible(page, sel):
                triggers.append(sel)
                if len(triggers) >= 4:
                    break

        # 3. JavaScript 텍스트 탐색
        text_trigger = await self._find_trigger_by_text(page)
        if text_trigger and text_trigger not in triggers:
            triggers.append(text_trigger)

        return triggers

    @staticmethod
    async def _is_element_visible(page, selector):
        try:
            el = await page.query_selector(selector)
            if el and await el.is_visible():
                return True
        except Exception:
            pass
        return False

    @staticmethod
    async def _find_trigger_by_text(page):
        """'첨부' 관련 텍스트를 가진 클릭 가능 요소를 JS로 탐색"""
        try:
            return await page.evaluate("""() => {
                const keywords = ['첨부', '파일 추가', 'attach', 'Attach'];
                for (const kw of keywords) {
                    for (const attr of ['title', 'aria-label']) {
                        const el = document.querySelector('[' + attr + '*="' + kw + '"]');
                        if (el && el.offsetParent !== null) {
                            const a = el.getAttribute(attr);
                            return '[' + attr + '="' + a + '"]';
                        }
                    }
                }
                for (const tag of ['a', 'button', 'label', '[role="button"]']) {
                    const els = document.querySelectorAll(tag);
                    for (const el of els) {
                        const txt = (el.textContent || '').trim();
                        if (txt && keywords.some(k => txt.includes(k)) && el.offsetParent !== null) {
                            if (el.id) return '#' + CSS.escape(el.id);
                            const t = el.getAttribute('title');
                            if (t) return '[title="' + t + '"]';
                            const a = el.getAttribute('aria-label');
                            if (a) return '[aria-label="' + a + '"]';
                        }
                    }
                }
                return null;
            }""")
        except Exception:
            return None

    # ─────────────────────────────────────────
    # 전략 1: file_chooser
    # ─────────────────────────────────────────

    async def _upload_via_file_chooser(self, page, trigger_selector, file_path):
        """expect_file_chooser() + 클릭"""
        try:
            async with page.expect_file_chooser(timeout=3000) as fc_info:
                await page.click(trigger_selector, timeout=3000)
            file_chooser = await fc_info.value
            await file_chooser.set_files(file_path)
            await page.wait_for_timeout(1500)
            logger.info(f"[FileUpload] file_chooser 성공: '{trigger_selector}'")
            return {"status": "success", "action": "upload_file_chooser", "file": file_path}
        except Exception as e:
            logger.info(f"[FileUpload] file_chooser 실패 ('{trigger_selector}'): {type(e).__name__}")
            return None

    # ─────────────────────────────────────────
    # 전략 3: 클릭 → file input 출현 → set_input_files
    # ─────────────────────────────────────────

    async def _upload_via_click_then_input(self, page, trigger_selector, file_path):
        """버튼 클릭 후 나타나는 file input에 파일 설정"""
        try:
            await page.click(trigger_selector, timeout=3000)
            await page.wait_for_timeout(2000)

            result = await self._try_set_input_files_all(page, file_path)
            if result:
                logger.info(f"[FileUpload] click+input 성공: '{trigger_selector}'")
            return result
        except Exception as e:
            logger.info(f"[FileUpload] click+input 실패 ('{trigger_selector}'): {e}")
            return None

    # ─────────────────────────────────────────
    # 공통: 페이지의 모든 file input에 set_input_files 시도
    # ─────────────────────────────────────────

    async def _try_set_input_files_all(self, page, file_path):
        """페이지의 모든 input[type='file']에 파일 설정 시도"""
        try:
            file_inputs = await page.query_selector_all("input[type='file']")
            logger.info(f"[FileUpload] file input {len(file_inputs)}개 발견")

            for i, fi in enumerate(file_inputs):
                try:
                    await fi.set_input_files(file_path)
                    await fi.dispatch_event("change")
                    await fi.dispatch_event("input")
                    await page.wait_for_timeout(2000)

                    if await self._verify_upload(page, file_path):
                        logger.info(f"[FileUpload] set_input_files 성공 (input[{i}])")
                        return {"status": "success", "action": "upload_set_input", "file": file_path}
                except Exception as e:
                    logger.info(f"[FileUpload] set_input_files input[{i}] 실패: {e}")

            return None
        except Exception as e:
            logger.info(f"[FileUpload] set_input_files_all 실패: {e}")
            return None

    # ─────────────────────────────────────────
    # 전략 5: 직접 set_input_files (최후 수단)
    # ─────────────────────────────────────────

    async def _upload_via_direct_input(self, page, selector, file_path):
        """CSS selector로 직접 set_input_files — 성공하면 검증 없이 반환"""
        try:
            await page.set_input_files(selector, file_path)
            el = await page.query_selector(selector)
            if el:
                await el.dispatch_event("change")
                await el.dispatch_event("input")
            await page.wait_for_timeout(1500)

            if await self._verify_upload(page, file_path):
                logger.info(f"[FileUpload] direct input 성공+검증: '{selector}'")
                return {"status": "success", "action": "upload_direct_verified", "file": file_path}

            # set_input_files 자체는 에러 없이 완료 → 검증 미확인이지만 반환
            logger.warning(f"[FileUpload] direct input: set_input_files OK, 검증 미확인")
            return {"status": "success", "action": "upload_direct_unverified", "file": file_path}
        except Exception as e:
            logger.info(f"[FileUpload] direct input 실패 ('{selector}'): {e}")
            return None

    # ─────────────────────────────────────────
    # 업로드 검증
    # ─────────────────────────────────────────

    @staticmethod
    async def _verify_upload(page, file_path):
        """첨부파일 영역에 파일명이 나타났는지 확인"""
        basename = os.path.basename(file_path)
        name_no_ext = os.path.splitext(basename)[0]
        verify_selectors = [
            "[class*='attach_list']", "[class*='file_list']",
            "[class*='attached']", "[class*='upload_list']",
            "[class*='AttachList']", "[class*='FileList']",
            "[class*='file_item']", "[class*='fileName']",
            "[class*='file_name']", "[class*='fileList']",
        ]
        for sel in verify_selectors:
            try:
                el = await page.query_selector(sel)
                if el:
                    text = await el.inner_text()
                    if name_no_ext in text or basename in text:
                        return True
            except Exception:
                pass
        return False

    # ─────────────────────────────────────────
    # 파일 경로 해석 폴백
    # ─────────────────────────────────────────

    @staticmethod
    def _find_uploaded_file(file_path: str, resolver) -> str | None:
        basename = os.path.basename(file_path) if file_path else ""

        # 1단계: __upload_dir__
        upload_dir = resolver.context.get("__upload_dir__")
        if upload_dir and os.path.isdir(upload_dir):
            candidate = os.path.join(upload_dir, basename)
            if os.path.isfile(candidate):
                return candidate
            all_files = [f for f in os.listdir(upload_dir) if os.path.isfile(os.path.join(upload_dir, f))]
            if len(all_files) == 1:
                return os.path.join(upload_dir, all_files[0])

        # 2단계: __attached_file_N 변수 매칭
        for key, val in resolver.context.items():
            if key.startswith("__attached_file_") and isinstance(val, str):
                if basename and os.path.basename(val) == basename and os.path.isfile(val):
                    return val

        # 3단계: __attached_file_0 직접 사용
        attached_0 = resolver.context.get("__attached_file_0")
        if attached_0 and isinstance(attached_0, str) and os.path.isfile(attached_0):
            return attached_0

        # 4단계: uploads/agent/*/ 전체 스캔
        if basename:
            uploads_root = os.path.join(os.getcwd(), "uploads", "agent")
            if os.path.isdir(uploads_root):
                pattern = os.path.join(uploads_root, "**", basename)
                matches = _glob.glob(pattern, recursive=True)
                if matches:
                    matches.sort(key=os.path.getmtime, reverse=True)
                    return matches[0]

        return None
