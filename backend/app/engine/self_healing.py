"""
Self-Healing Selector Engine

셀렉터가 실패했을 때 LLM을 활용하여 페이지 HTML 구조를 분석하고
대체 셀렉터를 자동으로 생성하는 모듈.

동작 흐름:
  1. 원본 셀렉터로 요소 탐색 실패
  2. 페이지의 관련 HTML 영역을 추출 (성능을 위해 축약)
  3. LLM에 HTML 구조 + 원래 의도를 전달하여 대체 셀렉터 생성
  4. 대체 셀렉터로 재시도
  5. 전체 과정을 로그에 기록

사용법:
  from backend.app.engine.self_healing import SelfHealingSelector
  healer = SelfHealingSelector()
  element = await healer.find_element(page, selector, purpose="클릭할 버튼")
"""

import json
import os
import re
import asyncio
from datetime import datetime
from typing import Optional, Dict, Any, List


class SelfHealingSelector:
    """
    LLM 기반 자동 셀렉터 복구 엔진.

    셀렉터가 실패하면:
      1. 주변 HTML 구조를 추출
      2. LLM에 대체 셀렉터 생성을 요청
      3. 대체 셀렉터로 재시도
      4. 모든 복구 시도를 로그에 기록
    """

    # HTML 추출 시 최대 길이 (LLM 토큰 제한 고려)
    MAX_HTML_LENGTH = 8000
    # 최대 복구 시도 횟수
    MAX_HEAL_ATTEMPTS = 3
    # 복구 이력 저장
    _heal_history: List[Dict[str, Any]] = []

    def __init__(self, llm_client=None):
        """
        Args:
            llm_client: LLM 클라이언트 인스턴스 (없으면 규칙 기반 폴백)
        """
        self._llm = llm_client
        self._log_entries: List[Dict[str, Any]] = []

    @property
    def heal_log(self) -> List[Dict[str, Any]]:
        return self._log_entries

    def _add_log(self, level: str, message: str, details: dict = None):
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": level,
            "message": message,
            "details": details or {},
        }
        self._log_entries.append(entry)
        prefix = "[SelfHealing]"
        print(f"{prefix} [{level.upper()}] {message}")

    # ──────────────────────────────────────────────
    #  메인 API
    # ──────────────────────────────────────────────

    async def find_element(
        self,
        page,
        original_selector: str,
        purpose: str = "",
        timeout: int = 5000,
    ) -> tuple:
        """
        요소를 찾되, 실패하면 자동 복구를 시도.

        Returns:
            (locator, used_selector, healed: bool)
            - locator: Playwright Locator 객체
            - used_selector: 실제 사용된 셀렉터
            - healed: 셀프힐링이 적용되었는지 여부

        Raises:
            Exception: 모든 복구 시도 실패 시
        """
        # 1차: 원본 셀렉터 시도
        try:
            locator = page.locator(original_selector).first
            count = await locator.count()
            if count > 0:
                await locator.wait_for(state="attached", timeout=timeout)
                return locator, original_selector, False
        except Exception:
            pass

        self._add_log("warn", f"원본 셀렉터 실패: '{original_selector}'", {
            "purpose": purpose,
            "url": page.url,
        })

        # 2단계: 규칙 기반 대체 셀렉터 생성
        rule_based_alternatives = self._generate_rule_based_alternatives(original_selector)

        for alt_selector in rule_based_alternatives:
            try:
                locator = page.locator(alt_selector).first
                count = await locator.count()
                if count > 0:
                    await locator.wait_for(state="attached", timeout=timeout)
                    self._add_log("info", f"규칙 기반 복구 성공: '{alt_selector}'", {
                        "original": original_selector,
                        "healed_to": alt_selector,
                        "method": "rule_based",
                    })
                    self._record_heal(original_selector, alt_selector, "rule_based", page.url)
                    return locator, alt_selector, True
            except Exception:
                continue

        # 3단계: LLM 기반 복구
        if self._llm:
            healed = await self._llm_heal(page, original_selector, purpose, timeout)
            if healed:
                return healed

        # 4단계: HTML 구조 분석 기반 폴백 (LLM 없이)
        structural_alternatives = await self._analyze_html_structure(page, original_selector, purpose)
        for alt_selector in structural_alternatives:
            try:
                locator = page.locator(alt_selector).first
                count = await locator.count()
                if count > 0:
                    await locator.wait_for(state="attached", timeout=timeout)
                    self._add_log("info", f"구조 분석 복구 성공: '{alt_selector}'", {
                        "original": original_selector,
                        "healed_to": alt_selector,
                        "method": "structural_analysis",
                    })
                    self._record_heal(original_selector, alt_selector, "structural_analysis", page.url)
                    return locator, alt_selector, True
            except Exception:
                continue

        # 모든 시도 실패
        self._add_log("error", f"모든 복구 시도 실패: '{original_selector}'", {
            "purpose": purpose,
            "attempted_selectors": rule_based_alternatives + structural_alternatives,
        })
        raise Exception(
            f"[SelfHealing] 셀렉터 '{original_selector}' 복구 실패. "
            f"시도한 대체 셀렉터: {len(rule_based_alternatives) + len(structural_alternatives)}개"
        )

    # ──────────────────────────────────────────────
    #  규칙 기반 대체 셀렉터 생성
    # ──────────────────────────────────────────────

    def _generate_rule_based_alternatives(self, selector: str) -> List[str]:
        """
        원본 셀렉터를 분석하여 규칙 기반 대체 셀렉터를 생성.

        규칙:
          - ID 기반: #id → [id="id"], [data-id="id"]
          - 클래스 기반: .class → [class*="class"]
          - 속성 기반: [attr="val"] → [attr*="val"]
          - text= 기반: 텍스트 내용으로 매칭
          - nth-child 제거
          - 직계 자식(>) 를 후손( )으로 완화
        """
        alternatives = []

        # 1. > (직계 자식)을 공백(후손)으로 완화
        if " > " in selector:
            relaxed = selector.replace(" > ", " ")
            alternatives.append(relaxed)

        # 2. :nth-child, :nth-of-type 제거
        nth_removed = re.sub(r':nth-(?:child|of-type)\(\d+\)', '', selector)
        if nth_removed != selector and nth_removed.strip():
            alternatives.append(nth_removed.strip())

        # 3. ID 기반 대체
        id_match = re.match(r'^#([\w-]+)$', selector.strip())
        if id_match:
            id_val = id_match.group(1)
            alternatives.extend([
                f'[id="{id_val}"]',
                f'[data-id="{id_val}"]',
                f'[id*="{id_val}"]',
            ])

        # 4. 클래스 기반 대체 — 부분 매칭
        class_match = re.match(r'^\.([\w-]+)$', selector.strip())
        if class_match:
            cls = class_match.group(1)
            alternatives.extend([
                f'[class*="{cls}"]',
                f'[class*="{cls.split("-")[0]}"]' if "-" in cls else None,
            ])

        # 5. 복합 셀렉터에서 마지막 부분만 사용
        parts = selector.strip().split()
        if len(parts) > 2:
            alternatives.append(parts[-1])
            alternatives.append(" ".join(parts[-2:]))

        # 6. 정확한 속성 매칭을 부분 매칭으로 완화
        attr_exact = re.findall(r'\[(\w[\w-]*)="([^"]+)"\]', selector)
        if attr_exact:
            for attr, val in attr_exact:
                relaxed_attr = selector.replace(
                    f'[{attr}="{val}"]',
                    f'[{attr}*="{val}"]'
                )
                if relaxed_attr != selector:
                    alternatives.append(relaxed_attr)
                # 값의 핵심 부분만으로 부분 매칭
                if "-" in val:
                    core = val.split("-")[0]
                    alternatives.append(f'[{attr}*="{core}"]')

        # 7. aria-label 기반 폴백 (Google 등 접근성 속성 활용 사이트)
        # name 속성에서 aria-label 대체 생성
        name_match = re.search(r'\[name="([^"]+)"\]|input\[name="([^"]+)"\]', selector)
        if name_match:
            name_val = name_match.group(1) or name_match.group(2)
            alternatives.extend([
                f'[aria-label*="{name_val}"]',
                f'input[aria-label*="{name_val}"]',
                f'[name="{name_val}"], [aria-label="{name_val}"]',
            ])

        # 8. placeholder 기반 폴백
        placeholder_match = re.search(r'\[placeholder[*~]?="([^"]+)"\]', selector)
        if placeholder_match:
            ph_val = placeholder_match.group(1)
            alternatives.extend([
                f'[placeholder*="{ph_val}"]',
                f'input[placeholder*="{ph_val}"]',
            ])

        # 9. type="email"/"text" 등 input 타입 기반 폴백
        type_match = re.search(r'input\[type="(email|text|password|search)"\]', selector)
        if type_match:
            input_type = type_match.group(1)
            alternatives.extend([
                f'input[type="{input_type}"]',
                f'[role="textbox"]',
                f'input[autocomplete="{input_type}"]',
            ])

        # None 제거 및 중복 제거
        seen = set()
        unique = []
        for alt in alternatives:
            if alt and alt not in seen and alt != selector:
                seen.add(alt)
                unique.append(alt)

        return unique

    # ──────────────────────────────────────────────
    #  LLM 기반 복구
    # ──────────────────────────────────────────────

    async def _llm_heal(self, page, original_selector: str, purpose: str, timeout: int):
        """LLM을 사용하여 HTML 분석 후 대체 셀렉터 생성."""
        try:
            html_snippet = await self._extract_relevant_html(page, original_selector)
            if not html_snippet:
                return None

            prompt_messages = [
                {
                    "role": "system",
                    "content": (
                        "You are a web automation expert. Given an HTML structure and a CSS selector that failed to find an element, "
                        "analyze the HTML and suggest alternative CSS selectors that might work. "
                        "Return ONLY a JSON array of selector strings, ordered by likelihood of success. "
                        "Maximum 5 selectors. No explanation, no markdown, just the JSON array."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Failed selector: {original_selector}\n"
                        f"Purpose: {purpose or 'Find and interact with element'}\n"
                        f"Current URL: {page.url}\n\n"
                        f"HTML structure:\n{html_snippet}"
                    ),
                },
            ]

            self._add_log("info", "LLM에 대체 셀렉터 생성 요청 중...")
            response = await self._llm.chat(prompt_messages, temperature=0.1)
            content = response.get("content", "").strip()

            # JSON 배열 파싱
            selectors = self._parse_llm_selectors(content)
            if not selectors:
                self._add_log("warn", "LLM이 유효한 셀렉터를 반환하지 않음", {"raw_response": content[:500]})
                return None

            self._add_log("info", f"LLM 제안 셀렉터 {len(selectors)}개", {"selectors": selectors})

            for alt_selector in selectors:
                try:
                    locator = page.locator(alt_selector).first
                    count = await locator.count()
                    if count > 0:
                        await locator.wait_for(state="attached", timeout=timeout)
                        self._add_log("info", f"LLM 기반 복구 성공: '{alt_selector}'", {
                            "original": original_selector,
                            "healed_to": alt_selector,
                            "method": "llm",
                            "model": response.get("model", "unknown"),
                        })
                        self._record_heal(original_selector, alt_selector, "llm", page.url)
                        return locator, alt_selector, True
                except Exception:
                    continue

            self._add_log("warn", "LLM 제안 셀렉터 모두 실패")
            return None

        except Exception as e:
            self._add_log("warn", f"LLM 복구 중 오류: {e}")
            return None

    def _parse_llm_selectors(self, content: str) -> List[str]:
        """LLM 응답에서 셀렉터 배열 파싱."""
        # JSON 배열 직접 파싱 시도
        try:
            parsed = json.loads(content)
            if isinstance(parsed, list):
                return [s for s in parsed if isinstance(s, str) and s.strip()]
        except (json.JSONDecodeError, ValueError):
            pass

        # JSON 블록 추출 시도
        json_match = re.search(r'\[.*?\]', content, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
                if isinstance(parsed, list):
                    return [s for s in parsed if isinstance(s, str) and s.strip()]
            except (json.JSONDecodeError, ValueError):
                pass

        # 줄 단위 파싱 폴백
        lines = content.strip().split("\n")
        selectors = []
        for line in lines:
            cleaned = line.strip().strip('"').strip("'").strip(",").strip()
            if cleaned and not cleaned.startswith(("#", "//", "/*")):
                selectors.append(cleaned)
        return selectors[:5]

    # ──────────────────────────────────────────────
    #  HTML 구조 분석 (LLM 없이)
    # ──────────────────────────────────────────────

    async def _analyze_html_structure(
        self, page, original_selector: str, purpose: str
    ) -> List[str]:
        """
        페이지 HTML을 직접 분석하여 대체 셀렉터 생성.
        LLM 없이도 동작하는 규칙 기반 구조 분석.
        """
        alternatives = []
        try:
            # 텍스트 기반 셀렉터에서 텍스트 추출
            text_match = re.search(r'text[=*]?"?([^"]+)"?', original_selector, re.IGNORECASE)
            purpose_keywords = purpose.lower().split() if purpose else []

            # 1. 원본 셀렉터의 핵심 속성 추출
            tag_match = re.match(r'^(\w+)', original_selector)
            tag_name = tag_match.group(1) if tag_match else None

            # 2. aria-label, data-testid, role 등 접근성 속성 기반 셀렉터
            if purpose:
                keywords = [w for w in purpose.split() if len(w) > 1]
                for kw in keywords[:3]:
                    alternatives.extend([
                        f'[aria-label*="{kw}"]',
                        f'[data-testid*="{kw}"]',
                        f'[title*="{kw}"]',
                        f'[placeholder*="{kw}"]',
                    ])

            # 3. JavaScript로 유사 요소 탐색
            if tag_name:
                try:
                    found = await page.evaluate(f"""
                        (() => {{
                            const els = document.querySelectorAll('{tag_name}');
                            const results = [];
                            for (const el of els) {{
                                if (el.id) results.push('#{{}}'.replace('{{}}', el.id));
                                if (el.className && typeof el.className === 'string') {{
                                    const cls = el.className.trim().split(/\\s+/)[0];
                                    if (cls) results.push('{tag_name}.' + cls);
                                }}
                            }}
                            return results.slice(0, 5);
                        }})()
                    """)
                    if found:
                        alternatives.extend(found)
                except Exception:
                    pass

            # 4. 셀렉터에 포함된 클래스명으로 부분 매칭 탐색
            class_names = re.findall(r'\.([\w-]+)', original_selector)
            for cls in class_names:
                try:
                    found_count = await page.evaluate(f"""
                        document.querySelectorAll('[class*="{cls}"]').length
                    """)
                    if found_count > 0 and found_count < 20:
                        alternatives.append(f'[class*="{cls}"]')
                except Exception:
                    pass

        except Exception as e:
            self._add_log("warn", f"HTML 구조 분석 오류: {e}")

        # 중복 제거
        seen = set()
        unique = []
        for alt in alternatives:
            if alt and alt not in seen and alt != original_selector:
                seen.add(alt)
                unique.append(alt)

        return unique[:10]

    # ──────────────────────────────────────────────
    #  HTML 추출
    # ──────────────────────────────────────────────

    async def _extract_relevant_html(self, page, selector: str) -> str:
        """
        페이지에서 셀렉터와 관련된 HTML 영역을 추출.
        전체 HTML은 너무 크므로, 핵심 영역만 추출.
        """
        try:
            # 방법 1: body의 직계 자식 구조 추출
            html = await page.evaluate("""
                (() => {
                    function summarize(el, depth) {
                        if (depth > 4) return '';
                        const tag = el.tagName?.toLowerCase() || '';
                        if (!tag || ['script', 'style', 'noscript', 'svg', 'path'].includes(tag)) return '';

                        let attrs = '';
                        if (el.id) attrs += ` id="${el.id}"`;
                        if (el.className && typeof el.className === 'string') {
                            const cls = el.className.trim();
                            if (cls) attrs += ` class="${cls.substring(0, 100)}"`;
                        }
                        ['href', 'src', 'data-testid', 'aria-label', 'role', 'type', 'name', 'placeholder', 'title'].forEach(a => {
                            const v = el.getAttribute?.(a);
                            if (v) attrs += ` ${a}="${v.substring(0, 80)}"`;
                        });

                        const children = Array.from(el.children || []);
                        if (children.length === 0) {
                            const text = (el.textContent || '').trim().substring(0, 50);
                            return `<${tag}${attrs}>${text}</${tag}>`;
                        }

                        const childHtml = children.map(c => summarize(c, depth + 1)).filter(Boolean).join('\\n');
                        return `<${tag}${attrs}>\\n${childHtml}\\n</${tag}>`;
                    }

                    const main = document.querySelector('main') || document.querySelector('[role="main"]') || document.body;
                    return summarize(main, 0);
                })()
            """)

            if html and len(html) > self.MAX_HTML_LENGTH:
                html = html[:self.MAX_HTML_LENGTH] + "\n... (truncated)"

            return html

        except Exception as e:
            self._add_log("warn", f"HTML 추출 실패: {e}")
            return ""

    # ──────────────────────────────────────────────
    #  복구 이력 관리
    # ──────────────────────────────────────────────

    def _record_heal(self, original: str, healed: str, method: str, url: str):
        """복구 성공 이력 저장 (향후 동일 셀렉터 실패 시 바로 적용)."""
        record = {
            "timestamp": datetime.utcnow().isoformat(),
            "original_selector": original,
            "healed_selector": healed,
            "method": method,
            "url": url,
        }
        SelfHealingSelector._heal_history.append(record)

        # 최대 100개까지만 보관
        if len(SelfHealingSelector._heal_history) > 100:
            SelfHealingSelector._heal_history = SelfHealingSelector._heal_history[-50:]

    @classmethod
    def get_heal_history(cls) -> List[Dict[str, Any]]:
        """전체 복구 이력 반환."""
        return cls._heal_history.copy()

    @classmethod
    def find_previous_heal(cls, original_selector: str, url: str = None) -> Optional[str]:
        """
        이전에 동일 셀렉터가 복구된 적이 있으면 해당 셀렉터 반환.
        (캐시 기반 빠른 복구)
        """
        for record in reversed(cls._heal_history):
            if record["original_selector"] == original_selector:
                if url is None or record["url"] == url:
                    return record["healed_selector"]
        return None
