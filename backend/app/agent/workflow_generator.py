"""
WorkflowGenerator -- 자연어 지시 -> 워크플로우 정의 생성.

2단계 접근:
  1. WorkflowPlanner: LLM에게 간단한 steps 배열 생성 요청
  2. WorkflowBuilder: steps 배열을 완전한 definition(nodes + edges)으로 변환 (순수 Python)
"""

import json
import logging
import uuid
from typing import Dict, Any, List, Tuple, Optional

from .llm_client import BaseLLMClient

logger = logging.getLogger("rpa.agent.generator")


# ──────────────────────────────────────────────
# LLM 시스템 프롬프트: 27개 노드 타입 레퍼런스
# ──────────────────────────────────────────────

PLAN_SYSTEM_PROMPT = """RPA 워크플로우 설계 전문가. 사용자 지시를 Playwright 실행 가능한 JSON 계획으로 변환.

■ 노드 타입:
url_navigate(url) | click(selector) | text_input(selector,value) | text_extract(selector,variable_name,all) | screenshot(fileName) | wait(ms)
keyboard(key/text) | select_option(selector,value/label) | hover(selector) | scroll(direction,amount) | element_exists(selector,variable_name)
tab_manage(action,url/index) | iframe(selector,action) | alert_handle(action) | http_request(url,method,variable_name) | js_execute(script,variable_name)
excel_write(filePath,data,sheet) | excel_read(file_path) | save_json(data,filePath) | save_txt(text,filePath) | csv_read(filePath)
file_upload(selector,filePath) | file_download(filePath) | cookie(action,name,value) | condition(condition) | loop(items,body) | log(message)
email_send(to,subject,body,attachments) | smart_email_send(to,topic,attachments,attach_all,tone,language)

■ smart_email_send 사용법 (AI 메일):
  - 사용자가 "메일 보내줘", "이메일 발송" 등을 요청하면 이 노드를 사용
  - topic만 넣으면 AI가 제목+본문 자동 생성, subject/body 직접 지정도 가능
  - SMTP는 환경변수에서 자동 로드됨 (네이버 로그인 불필요)
  - 첨부: attachments에 파일명 쉼표 구분, attach_all="true"면 output 전체 첨부
  - 예: {"type":"smart_email_send","label":"AI 메일 발송","params":{"to":"{{recipient_email}}","topic":"인공지능 뉴스 수집 결과 리포트","attachments":"report.xlsx","tone":"formal","language":"ko"}}
  - 네이버 브라우저 메일이 아닌 SMTP 직접 발송이므로, 네이버 로그인 단계가 필요 없음

■ 변수: {{변수명}} 형식. text_extract의 variable_name으로 저장 후 참조.

■ 필수 규칙:
1. 사이트 검색은 URL 쿼리파라미터로: url_navigate에 검색어 포함
2. 대기 전략 (우선순위):
   - 1순위: wait(selector, timeout) — 특정 요소가 나타날 때까지 대기. 예: {"selector":"#id","timeout":10000}
   - 2순위: wait(ms) — 고정 대기. 짧게만 사용 (500~2000ms). 예: {"ms":1000}
   - 절대 7000ms 이상의 고정 대기 사용 금지. 페이지 전환 후에는 반드시 selector 기반 대기 사용
3. CSS 셀렉터는 반드시 아래 검증 목록 사용. 모르는 사이트는 #id, [name="..."], [type="..."] 등 표준 속성 사용
4. iframe 안의 요소 입력은 반드시: iframe(enter) → 입력/키보드 → iframe(exit) 순서
5. 콘텐츠 생성 규칙: 메일 제목, 메일 본문, 메시지 내용 등 텍스트 콘텐츠 변수는 반드시 구체적이고 자연스러운 한국어 문장으로 직접 작성. "메일 제목", "메일 본문 내용", "내용을 입력하세요" 같은 플레이스홀더 절대 금지. 예: mail_subject="안녕하세요, 업무 협조 요청드립니다", mail_body="안녕하세요.\n\n요청하신 자료를 전달드립니다.\n\n감사합니다."
6. 자격증명 규칙: 오직 로그인 아이디/비밀번호 변수(naver_id, naver_pw, login_id, password 등)만 빈 문자열("")로 설정. 수신자 이메일(recipient), 검색어, 메일 내용 등 일반 값은 지시문에서 추출하거나 AI가 적절한 값을 생성하여 채울 것
7. js_execute 사용 금지: 네이버 메일 등 검증된 사이트에서는 절대 js_execute로 DOM 조작하지 말것. 반드시 click, keyboard, text_input 등 전용 노드와 검증된 셀렉터 사용
8. 금지된 셀렉터: .chip_input input, .to_field input, input.subject_text, .btn_send, [placeholder*=받는] — 이들은 작동하지 않는 잘못된 셀렉터. 네이버 메일은 반드시 아래 검증 목록의 셀렉터만 사용
9. 메일 발송 선택 기준: 사용자가 "네이버에 로그인해서 메일 보내줘"처럼 브라우저 메일을 명시하면 네이버 메일 보내기 절차 사용. 그 외 "메일 보내줘"는 smart_email_send 사용 (SMTP, 로그인 불필요)

■ 검증된 셀렉터:
[쿠팡] URL: https://www.coupang.com/np/search?component=&q={{search_query}}&channel=user
  상품명: [class*="productName"] | 가격: [class*="priceValue"]
[구글] URL: https://www.google.com/search?q={{search_query}}
  제목: h3
[네이버 검색] URL: https://search.naver.com/search.naver?query={{search_query}}
  제목: [class*="title"]
[네이버 로그인] URL: https://nid.naver.com/nidlogin.login
  아이디: #id | 비밀번호: #pw | 로그인버튼: .btn_login
[네이버 메일 보내기] 로그인 후 메일 작성 절차 (반드시 이 순서와 대기시간을 준수):
  1) url_navigate → https://mail.naver.com/write
  2) wait(ms:3000) → 메일 페이지 초기 로딩 대기 (필수! 페이지 리다이렉트 발생 가능)
  3) wait(selector:"#recipient_input_element", timeout:30000) → 받는사람 필드 대기 (30초, 로딩 느림)
  4) click → #recipient_input_element (받는사람 필드 클릭)
  5) keyboard(text) → 수신자이메일
  6) keyboard(key:"Enter") → 수신자 확정(칩 변환)
  7) keyboard(key:"Escape") → 검색 드롭다운 닫기
  8) wait(ms:1000)
  9) click → #subject_title (제목 필드 클릭)
  10) keyboard(text) → 제목 입력
  11) iframe(selector:".editor_area iframe", action:"enter") → 본문 iframe 진입
  12) click → body (본문 영역 클릭)
  13) keyboard(text) → 본문 내용 타이핑
  14) iframe(action:"exit") → 메인 프레임 복귀
  15) wait(ms:1000)
  15.5) [첨부파일이 있을 때] file_upload(selector:"input[type='file']", filePath:"{{__attached_file_0}}") → 각 첨부파일마다 반복 (__attached_file_0, __attached_file_1, ...)
  15.6) wait(ms:2000) → 파일 업로드 완료 대기
  16) click → button.button_write_task (보내기 버튼)
■ 첨부파일 규칙:
  - 사용자가 파일을 첨부한 경우, [첨부 파일: ...] 정보가 지시문에 포함됨
  - 파일 경로는 {{__attached_file_0}}, {{__attached_file_1}} 변수로 자동 주입됨
  - variables에 __attached_file_N을 선언하지 말것 (엔진이 자동 주입)
  - 첨부파일 업로드는 file_upload 노드 사용: file_upload(selector:"input[type='file']", filePath:"{{__attached_file_0}}")
  - 메일에 첨부 시: 보내기 버튼 클릭 전에 file_upload 단계를 추가
[일반 로그인 패턴]
  아이디: input[name="username"], input[type="email"], #username, #email, #id
  비밀번호: input[name="password"], input[type="password"], #password, #pw
  로그인버튼: button[type="submit"], .btn_login, #loginBtn
[네이버 뉴스 검색] URL: https://search.naver.com/search.naver?where=news&query={{search_query}}
  헤드라인: .news_tit, .sa_text_strong
  요약: .news_dsc, .sa_text_lede
  언론사: .info_group .press, .sa_text_press
[네이버 금융] URL: https://finance.naver.com
  KOSPI: #KOSPI_now
  KOSDAQ: #KOSDAQ_now
  변동률: .rate_info .blind

■ 뉴스/데이터 크롤링 규칙:
- 네이버 뉴스 검색은 반드시 where=news 파라미터 사용: https://search.naver.com/search.naver?where=news&query={{search_query}}
- text_extract에서 all="true" 사용하여 다중 요소 추출
- 크롤링 워크플로우는 반드시 마지막에 save_json 또는 excel_write 또는 save_txt로 결과 저장
- 뉴스 헤드라인 추출 시 .news_tit 또는 .sa_text_strong 셀렉터 사용

■ 시황 분석 메일 규칙:
- 금융 데이터 수집 후 메일 발송은 smart_email_send 노드 사용 (SMTP 직접 발송, 로그인 불필요)
- topic에 추출한 변수를 포함하면 AI가 해당 데이터를 기반으로 분석 본문을 자동 생성
- 예: topic="오늘의 KOSPI({{kospi}}) 시황 분석" → AI가 지수를 언급하며 분석 글 작성

■ 출력 (JSON만, 다른 텍스트 금지):
{"name":"이름","description":"설명","variables":{"key":"val"},"steps":[{"type":"...","label":"...","params":{...}}]}

■ 예시1: "쿠팡에서 기저귀 검색 후 엑셀 저장"
{"name":"쿠팡 상품 정리","description":"쿠팡 검색 결과를 엑셀로 저장","variables":{"search_query":"기저귀","output_file":"result.xlsx"},"steps":[{"type":"url_navigate","label":"쿠팡 검색","params":{"url":"https://www.coupang.com/np/search?component=&q={{search_query}}&channel=user"}},{"type":"wait","label":"로드 대기","params":{"ms":7000}},{"type":"text_extract","label":"상품명 추출","params":{"selector":"[class*=\\"productName\\"]","variable_name":"names","all":"true"}},{"type":"text_extract","label":"가격 추출","params":{"selector":"[class*=\\"priceValue\\"]","variable_name":"prices","all":"true"}},{"type":"excel_write","label":"엑셀 저장","params":{"filePath":"{{output_file}}","data":"{{names}}","sheet":"상품명"}},{"type":"excel_write","label":"가격 저장","params":{"filePath":"{{output_file}}","data":"{{prices}}","sheet":"가격"}},{"type":"log","label":"완료","params":{"message":"완료","level":"info"}}]}

■ 예시2: "네이버에 로그인해서 test@test.com에 메일 보내기"
{"name":"네이버 메일 발송","description":"네이버 로그인 후 메일 작성 및 발송","variables":{"naver_id":"","naver_pw":"","recipient":"test@test.com","mail_subject":"안녕하세요, 메일 전달드립니다","mail_body":"안녕하세요.\n\n요청하신 내용을 전달드립니다.\n\n감사합니다."},"steps":[{"type":"url_navigate","label":"네이버 로그인","params":{"url":"https://nid.naver.com/nidlogin.login"}},{"type":"wait","label":"로그인 페이지 대기","params":{"selector":"#id","timeout":10000}},{"type":"text_input","label":"아이디 입력","params":{"selector":"#id","value":"{{naver_id}}"}},{"type":"text_input","label":"비밀번호 입력","params":{"selector":"#pw","value":"{{naver_pw}}"}},{"type":"click","label":"로그인 버튼 클릭","params":{"selector":".btn_login"}},{"type":"wait","label":"로그인 완료 대기","params":{"selector":"a[href*='mail.naver.com'],.link_service,[class*=MyView]","timeout":15000}},{"type":"wait","label":"로그인 세션 안정화","params":{"ms":3000}},{"type":"url_navigate","label":"메일 작성 페이지","params":{"url":"https://mail.naver.com/write"}},{"type":"wait","label":"메일 페이지 초기 로딩","params":{"ms":3000}},{"type":"wait","label":"메일 페이지 대기","params":{"selector":"#recipient_input_element","timeout":30000}},{"type":"click","label":"받는사람 필드 클릭","params":{"selector":"#recipient_input_element"}},{"type":"keyboard","label":"받는사람 입력","params":{"text":"{{recipient}}"}},{"type":"keyboard","label":"받는사람 확정","params":{"key":"Enter"}},{"type":"keyboard","label":"드롭다운 닫기","params":{"key":"Escape"}},{"type":"wait","label":"입력 대기","params":{"ms":1000}},{"type":"click","label":"제목 필드 클릭","params":{"selector":"#subject_title"}},{"type":"keyboard","label":"제목 입력","params":{"text":"{{mail_subject}}"}},{"type":"wait","label":"제목 입력 대기","params":{"ms":500}},{"type":"iframe","label":"본문 iframe 진입","params":{"selector":".editor_area iframe","action":"enter"}},{"type":"click","label":"본문 영역 클릭","params":{"selector":"body"}},{"type":"keyboard","label":"본문 입력","params":{"text":"{{mail_body}}"}},{"type":"iframe","label":"본문 iframe 나가기","params":{"action":"exit"}},{"type":"wait","label":"전송 준비 대기","params":{"ms":1000}},{"type":"click","label":"보내기 버튼 클릭","params":{"selector":"button.button_write_task"}},{"type":"wait","label":"전송 완료 대기","params":{"ms":3000}},{"type":"log","label":"완료","params":{"message":"메일 전송 완료","level":"info"}}]}

■ 예시3: "네이버 뉴스 헤드라인 10개 수집해서 저장"
{"name":"뉴스 헤드라인 수집","description":"네이버 뉴스 검색 후 헤드라인을 JSON으로 저장","variables":{"search_query":"인공지능","output_file":"news_headlines.json"},"steps":[{"type":"url_navigate","label":"네이버 뉴스 검색","params":{"url":"https://search.naver.com/search.naver?where=news&query={{search_query}}"}},{"type":"wait","label":"뉴스 로딩 대기","params":{"selector":".news_tit, .sa_text_strong","timeout":10000}},{"type":"text_extract","label":"헤드라인 추출","params":{"selector":".news_tit, .sa_text_strong","variable_name":"headlines","all":"true"}},{"type":"text_extract","label":"언론사 추출","params":{"selector":".info_group .press, .sa_text_press","variable_name":"press_names","all":"true"}},{"type":"save_json","label":"JSON 저장","params":{"filePath":"{{output_file}}","data":"{{headlines}}"}},{"type":"log","label":"완료","params":{"message":"뉴스 헤드라인 수집 완료","level":"info"}}]}

■ 예시4: "KOSPI 시세 수집해서 분석 메일 보내줘"
{"name":"시장 분석 리포트","description":"KOSPI/KOSDAQ 시세 수집 후 AI 분석 메일 발송","variables":{"recipient_email":"","output_file":"market_data.json"},"steps":[{"type":"url_navigate","label":"네이버 금융","params":{"url":"https://finance.naver.com"}},{"type":"wait","label":"금융 페이지 대기","params":{"selector":"#KOSPI_now","timeout":10000}},{"type":"text_extract","label":"KOSPI 지수","params":{"selector":"#KOSPI_now","variable_name":"kospi"}},{"type":"text_extract","label":"KOSDAQ 지수","params":{"selector":"#KOSDAQ_now","variable_name":"kosdaq"}},{"type":"save_json","label":"시세 저장","params":{"filePath":"{{output_file}}","data":"KOSPI: {{kospi}}, KOSDAQ: {{kosdaq}}"}},{"type":"smart_email_send","label":"분석 메일 발송","params":{"to":"{{recipient_email}}","topic":"오늘의 주식시장 분석 - KOSPI {{kospi}}, KOSDAQ {{kosdaq}} 기반 투자 동향 리포트","attach_all":"true","tone":"formal","language":"ko"}},{"type":"log","label":"완료","params":{"message":"시장 분석 리포트 발송 완료","level":"info"}}]}"""


VERIFIED_SELECTORS = {
    "coupang.com": {
        "productName": '[class*="productName"]',
        "priceValue": '[class*="priceValue"]',
    },
    "search.naver.com": {
        "title": '[class*="title"]',
        "news_title": ".news_tit, .sa_text_strong, [class*='sa_text_title']",
        "news_summary": ".news_dsc, .sa_text_lede, [class*='sa_text_body']",
        "news_press": ".info_group .press, .sa_text_press",
    },
    "news.naver.com": {
        "headline": ".sa_text_strong, .news_tit, [class*='sa_text_title']",
        "summary": ".sa_text_lede, .news_dsc",
        "press": ".sa_text_press, .press_logo img",
        "link": "a.news_tit, a[class*='sa_text_title']",
    },
    "google.com": {
        "title": "h3",
        "search_input": "textarea[name='q'], input[name='q']",
        "search_button": "input[name='btnK'], button[aria-label='Google Search']",
        "result_link": "div#search a h3, div.g a h3",
        "result_snippet": "div[data-sncf], div.VwiC3b, span.aCOpRe",
    },
    "finance.naver.com": {
        "kospi_index": "#KOSPI_now, .num_stock .stock_sts",
        "kosdaq_index": "#KOSDAQ_now",
        "market_info": ".market_data, #marketData",
        "change_rate": ".rate_info .blind, .num_stock .rate",
    },
    "nid.naver.com": {
        "id": "#id",
        "pw": "#pw",
        "login": ".btn_login",
    },
    "mail.naver.com": {
        "recipient": "#recipient_input_element",
        "subject": "#subject_title",
        "send": "button.button_write_task",
        "editor_iframe": ".editor_area iframe",
    },
}


class WorkflowPlanner:
    """LLM에게 워크플로우 계획(steps 배열)을 요청한다."""

    async def plan(
        self,
        instruction: str,
        llm: BaseLLMClient,
        error_feedback: Optional[str] = None,
    ) -> dict:
        """
        사용자 지시를 분석해 워크플로우 계획 JSON을 반환한다.

        Args:
            instruction: 사용자의 자연어 지시
            llm: LLM 클라이언트
            error_feedback: 이전 시도의 오류 메시지 (재시도 시 사용)

        Returns:
            {"name": str, "description": str, "variables": dict, "steps": list}

        Raises:
            ValueError: LLM 응답이 유효한 JSON이 아닐 때
        """
        user_content = f'[사용자 지시]\n"{instruction}"'

        if error_feedback:
            user_content += (
                f"\n\n[이전 오류 — 아래 문제를 수정해서 다시 생성하세요]\n{error_feedback}"
            )

        messages = [
            {"role": "system", "content": PLAN_SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]

        resp = await llm.chat(messages, temperature=0.2)
        plan = self._parse_json(resp["content"])

        # 기본 구조 검증
        if "steps" not in plan or not isinstance(plan["steps"], list):
            raise ValueError("LLM 응답에 steps 배열이 없습니다")
        if not plan["steps"]:
            raise ValueError("steps 배열이 비어 있습니다")
        if "name" not in plan:
            plan["name"] = f"AI 생성: {instruction[:20]}"
        if "variables" not in plan:
            plan["variables"] = {}

        # LLM이 잘못된 셀렉터를 생성했을 경우 자동 교정
        self._fix_selectors(plan)

        # js_execute에서 잘못된 DOM 셀렉터를 사용하는 노드 제거
        self._remove_bad_js_execute(plan)

        return plan

    # ── 잘못된 js_execute 노드 제거/교체 ──

    # 작동하지 않는 것으로 알려진 셀렉터 패턴
    BANNED_SELECTORS = [
        ".chip_input input", ".chip_input", ".to_field input", ".to_field",
        "input.subject_text", ".subject_text", ".btn_send",
        "[placeholder*=받는]", "[placeholder*=To]",
    ]

    def _remove_bad_js_execute(self, plan: dict):
        """js_execute 노드에서 알려진 잘못된 셀렉터가 포함된 경우 제거한다."""
        steps = plan.get("steps", [])
        to_remove = []
        for i, step in enumerate(steps):
            if step.get("type") != "js_execute":
                continue
            script = step.get("params", {}).get("script", "")
            for banned in self.BANNED_SELECTORS:
                if banned in script:
                    logger.info(f"잘못된 js_execute 제거 (banned selector '{banned}'): {step.get('label', '')}")
                    to_remove.append(i)
                    break

        # 역순으로 제거 (인덱스 밀림 방지)
        for i in reversed(to_remove):
            steps.pop(i)

    def _fix_selectors(self, plan: dict):
        """알려진 사이트의 셀렉터를 검증된 것으로 교정한다."""
        # 워크플로우에서 사용하는 URL 도메인 파악
        target_domains = []
        for step in plan.get("steps", []):
            if step.get("type") == "url_navigate":
                url = step.get("params", {}).get("url", "")
                for domain in VERIFIED_SELECTORS:
                    if domain in url and domain not in target_domains:
                        target_domains.append(domain)

        if not target_domains:
            return

        # 모든 매치된 도메인의 검증 셀렉터 통합
        verified = {}
        for domain in target_domains:
            verified.update(VERIFIED_SELECTORS[domain])

        # 셀렉터 사용하는 모든 노드 교정 (wait, hover 등도 포함)
        selector_node_types = {"text_extract", "text_input", "click", "iframe", "wait", "hover", "element_exists"}
        for step in plan.get("steps", []):
            if step.get("type") not in selector_node_types:
                continue
            params = step.get("params", {})
            selector = params.get("selector", "")
            if not selector:
                continue

            # 이미 검증된 셀렉터면 스킵
            already_verified = any(v == selector for v in verified.values())
            if already_verified:
                continue

            # 변수명, 라벨, 셀렉터 자체에서 의도 파악
            var_name = params.get("variable_name", "")
            value = params.get("value", "")
            label = step.get("label", "").lower()
            sel_lower = selector.lower()

            for key, correct_sel in verified.items():
                key_lower = key.lower()
                matched = False

                # 직접 키 매칭
                if key_lower in var_name.lower() or key_lower in label or key_lower in sel_lower:
                    matched = True
                # 의미 매칭: 쇼핑
                elif key_lower == "productname" and ("상품명" in label or "이름" in label):
                    matched = True
                elif key_lower == "pricevalue" and ("가격" in label or "price" in label):
                    matched = True
                # 의미 매칭: 로그인
                elif key_lower == "id" and ("아이디" in label or "id" in label) and step.get("type") == "text_input":
                    matched = True
                elif key_lower == "pw" and ("비밀번호" in label or "password" in label) and step.get("type") == "text_input":
                    matched = True
                elif key_lower == "login" and ("로그인" in label and ("버튼" in label or "클릭" in label)) and step.get("type") == "click":
                    matched = True
                # 의미 매칭: 메일
                elif key_lower == "recipient" and ("받는사람" in label or "받는 사람" in label or "수신" in label or "recipient" in label) and step.get("type") in ("click", "wait"):
                    matched = True
                elif key_lower == "subject" and ("제목" in label or "subject" in label) and step.get("type") == "click":
                    matched = True
                elif key_lower == "send" and ("보내기" in label or "전송" in label or "send" in label) and step.get("type") == "click":
                    matched = True
                elif key_lower == "editor_iframe" and ("본문" in label or "editor" in label or "iframe" in label) and step.get("type") == "iframe":
                    matched = True

                if matched:
                    old_sel = params["selector"]
                    params["selector"] = correct_sel
                    logger.info(f"셀렉터 자동 교정: '{old_sel}' → '{correct_sel}'")
                    break

    def _parse_json(self, text: str) -> dict:
        """LLM 응답에서 JSON을 추출한다."""
        import re

        text = text.strip()
        # 마크다운 코드블록 제거
        if "```" in text:
            match = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
            if match:
                text = match.group(1).strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON 파싱 실패: {str(e)}\n원본: {text[:300]}")


class WorkflowBuilder:
    """
    WorkflowPlanner의 plan을 완전한 워크플로우 definition(nodes + edges)으로 변환한다.
    순수 Python 로직 (LLM 미사용).
    """

    X_CENTER = 250
    X_TRUE_BRANCH = 80
    X_FALSE_BRANCH = 420
    X_LOOP_BODY = 420
    Y_SPACING = 120

    def build(self, plan: dict) -> Tuple[dict, dict]:
        """
        plan 딕셔너리를 (definition, variables) 튜플로 변환.

        Args:
            plan: WorkflowPlanner가 생성한 계획 딕셔너리

        Returns:
            (definition: {"nodes": [...], "edges": [...]}, variables: dict)
        """
        self._use_sequential_ids = False
        nodes: List[dict] = []
        edges: List[dict] = []

        # 시작: manual_trigger
        trigger_id = self._uuid()
        nodes.append({
            "id": trigger_id,
            "type": "manual_trigger",
            "position": {"x": self.X_CENTER, "y": 0},
            "data": {"label": "시작"},
        })

        # steps 순회하며 노드/엣지 생성
        prev_id, _ = self._build_steps(
            steps=plan.get("steps", []),
            nodes=nodes,
            edges=edges,
            prev_id=trigger_id,
            y_offset=self.Y_SPACING,
            x_pos=self.X_CENTER,
        )

        variables = plan.get("variables", {})
        definition = {"nodes": nodes, "edges": edges}
        return definition, variables

    def _build_steps(
        self,
        steps: List[dict],
        nodes: List[dict],
        edges: List[dict],
        prev_id: str,
        y_offset: int,
        x_pos: int,
    ) -> Tuple[str, int]:
        """
        steps 배열을 재귀적으로 노드/엣지로 변환.

        Returns:
            (last_node_id, next_y_offset)
        """
        for step in steps:
            node_type = step.get("type", "log")

            if node_type == "loop":
                prev_id, y_offset = self._build_loop(
                    step, nodes, edges, prev_id, y_offset, x_pos
                )
            elif node_type == "condition":
                prev_id, y_offset = self._build_condition(
                    step, nodes, edges, prev_id, y_offset, x_pos
                )
            else:
                node_id = self._uuid()
                node_data = {
                    "label": step.get("label", node_type),
                    "params": step.get("params", {}),
                }

                # text_extract의 variable_name을 outputVariable로 매핑
                params = step.get("params", {})
                if node_type == "text_extract" and "variable_name" in params:
                    node_data["outputVariable"] = params["variable_name"]

                nodes.append({
                    "id": node_id,
                    "type": node_type,
                    "position": {"x": x_pos, "y": y_offset},
                    "data": node_data,
                })

                edges.append({
                    "id": self._uuid(),
                    "source": prev_id,
                    "target": node_id,
                })

                prev_id = node_id
                y_offset += self.Y_SPACING

        return prev_id, y_offset

    def _build_loop(
        self,
        step: dict,
        nodes: List[dict],
        edges: List[dict],
        prev_id: str,
        y_offset: int,
        x_pos: int,
    ) -> Tuple[str, int]:
        """loop 노드와 body를 생성한다."""
        loop_id = self._uuid()
        params = step.get("params", {})

        nodes.append({
            "id": loop_id,
            "type": "loop",
            "position": {"x": x_pos, "y": y_offset},
            "data": {
                "label": step.get("label", "반복"),
                "params": params,
            },
        })

        # prev -> loop
        edges.append({
            "id": self._uuid(),
            "source": prev_id,
            "target": loop_id,
        })

        y_offset += self.Y_SPACING

        # loop body
        body = step.get("body", [])
        if body:
            body_last_id = loop_id
            body_y = y_offset

            body_last_id, body_y = self._build_steps(
                steps=body,
                nodes=nodes,
                edges=edges,
                prev_id=loop_id,
                y_offset=body_y,
                x_pos=self.X_LOOP_BODY,
            )

            # loop -> first body node (loop_body handle)
            # _build_steps가 이미 loop_id -> first body 엣지를 만들었으므로
            # 그 엣지의 sourceHandle을 loop_body로 수정
            for edge in reversed(edges):
                if edge["source"] == loop_id:
                    edge["sourceHandle"] = "loop_body"
                    break

            y_offset = body_y
        else:
            # body가 비어있어도 loop_body edge 필수 (validator 통과)
            # 더미 log 노드를 body로 생성
            dummy_body_id = self._uuid()
            nodes.append({
                "id": dummy_body_id,
                "type": "log",
                "position": {"x": self.X_LOOP_BODY, "y": y_offset},
                "data": {
                    "label": "반복 처리",
                    "params": {"message": "반복 항목 처리 중", "level": "info"},
                },
            })
            edges.append({
                "id": self._uuid(),
                "source": loop_id,
                "target": dummy_body_id,
                "sourceHandle": "loop_body",
            })
            y_offset += self.Y_SPACING

        # loop_done 노드 (다음 흐름과 연결하기 위한 포인트)
        # loop 자체를 prev_id로 반환하고, 다음 노드 연결 시 loop_done handle 사용
        # 대신 "merge" 포인트로 log 노드를 추가
        done_id = self._uuid()
        nodes.append({
            "id": done_id,
            "type": "log",
            "position": {"x": x_pos, "y": y_offset},
            "data": {
                "label": "반복 완료",
                "params": {"message": "반복이 완료되었습니다", "level": "info"},
            },
        })

        edges.append({
            "id": self._uuid(),
            "source": loop_id,
            "target": done_id,
            "sourceHandle": "loop_done",
        })

        y_offset += self.Y_SPACING
        return done_id, y_offset

    def _build_condition(
        self,
        step: dict,
        nodes: List[dict],
        edges: List[dict],
        prev_id: str,
        y_offset: int,
        x_pos: int,
    ) -> Tuple[str, int]:
        """condition 노드와 true/false 분기를 생성한다."""
        cond_id = self._uuid()
        params = step.get("params", {})

        nodes.append({
            "id": cond_id,
            "type": "condition",
            "position": {"x": x_pos, "y": y_offset},
            "data": {
                "label": step.get("label", "조건 분기"),
                "params": params,
            },
        })

        edges.append({
            "id": self._uuid(),
            "source": prev_id,
            "target": cond_id,
        })

        y_offset += self.Y_SPACING
        max_y = y_offset

        # true 분기
        body_true = step.get("body_true", [])
        true_last_id = cond_id
        if body_true:
            # true 첫 노드를 직접 생성해서 sourceHandle 연결
            true_first = body_true[0]
            true_first_id = self._uuid()
            true_first_data = {
                "label": true_first.get("label", true_first.get("type", "?")),
                "params": true_first.get("params", {}),
            }
            if true_first.get("type") == "text_extract" and "variable_name" in true_first.get("params", {}):
                true_first_data["outputVariable"] = true_first["params"]["variable_name"]

            nodes.append({
                "id": true_first_id,
                "type": true_first.get("type", "log"),
                "position": {"x": self.X_TRUE_BRANCH, "y": y_offset},
                "data": true_first_data,
            })

            edges.append({
                "id": self._uuid(),
                "source": cond_id,
                "target": true_first_id,
                "sourceHandle": "true",
            })

            true_y = y_offset + self.Y_SPACING

            # 나머지 true body
            if len(body_true) > 1:
                true_last_id, true_y = self._build_steps(
                    steps=body_true[1:],
                    nodes=nodes,
                    edges=edges,
                    prev_id=true_first_id,
                    y_offset=true_y,
                    x_pos=self.X_TRUE_BRANCH,
                )
            else:
                true_last_id = true_first_id
                true_y = y_offset + self.Y_SPACING

            max_y = max(max_y, true_y)
        else:
            true_last_id = None

        # false 분기
        body_false = step.get("body_false", [])
        false_last_id = cond_id
        if body_false:
            false_first = body_false[0]
            false_first_id = self._uuid()
            false_first_data = {
                "label": false_first.get("label", false_first.get("type", "?")),
                "params": false_first.get("params", {}),
            }
            if false_first.get("type") == "text_extract" and "variable_name" in false_first.get("params", {}):
                false_first_data["outputVariable"] = false_first["params"]["variable_name"]

            nodes.append({
                "id": false_first_id,
                "type": false_first.get("type", "log"),
                "position": {"x": self.X_FALSE_BRANCH, "y": y_offset},
                "data": false_first_data,
            })

            edges.append({
                "id": self._uuid(),
                "source": cond_id,
                "target": false_first_id,
                "sourceHandle": "false",
            })

            false_y = y_offset + self.Y_SPACING

            if len(body_false) > 1:
                false_last_id, false_y = self._build_steps(
                    steps=body_false[1:],
                    nodes=nodes,
                    edges=edges,
                    prev_id=false_first_id,
                    y_offset=false_y,
                    x_pos=self.X_FALSE_BRANCH,
                )
            else:
                false_last_id = false_first_id
                false_y = y_offset + self.Y_SPACING

            max_y = max(max_y, false_y)
        else:
            false_last_id = None

        # condition에 true/false edge가 없으면 빈 분기에도 추가 (validator 통과용)
        cond_edge_handles = {e.get("sourceHandle") for e in edges if e.get("source") == cond_id}
        if "true" not in cond_edge_handles:
            # 빈 true 분기: log 노드로 대체
            dummy_true_id = self._uuid()
            nodes.append({
                "id": dummy_true_id,
                "type": "log",
                "position": {"x": self.X_TRUE_BRANCH, "y": y_offset},
                "data": {"label": "조건 참", "params": {"message": "조건이 참입니다", "level": "info"}},
            })
            edges.append({
                "id": self._uuid(),
                "source": cond_id,
                "target": dummy_true_id,
                "sourceHandle": "true",
            })
            true_last_id = dummy_true_id
            max_y = max(max_y, y_offset + self.Y_SPACING)

        if "false" not in cond_edge_handles:
            dummy_false_id = self._uuid()
            nodes.append({
                "id": dummy_false_id,
                "type": "log",
                "position": {"x": self.X_FALSE_BRANCH, "y": y_offset},
                "data": {"label": "조건 거짓", "params": {"message": "조건이 거짓입니다", "level": "info"}},
            })
            edges.append({
                "id": self._uuid(),
                "source": cond_id,
                "target": dummy_false_id,
                "sourceHandle": "false",
            })
            false_last_id = dummy_false_id
            max_y = max(max_y, y_offset + self.Y_SPACING)

        # 병합 노드 (condition 이후 흐름 합류)
        merge_id = self._uuid()
        nodes.append({
            "id": merge_id,
            "type": "log",
            "position": {"x": x_pos, "y": max_y},
            "data": {
                "label": "분기 합류",
                "params": {"message": "조건 분기가 합류되었습니다", "level": "info"},
            },
        })

        if true_last_id and true_last_id != cond_id:
            edges.append({
                "id": self._uuid(),
                "source": true_last_id,
                "target": merge_id,
            })

        if false_last_id and false_last_id != cond_id:
            edges.append({
                "id": self._uuid(),
                "source": false_last_id,
                "target": merge_id,
            })

        return merge_id, max_y + self.Y_SPACING

    def build_nodes_only(self, plan: dict, start_id: int = 1) -> Tuple[List[dict], List[dict]]:
        """
        plan을 에디터 호환 노드/엣지 배열로 변환한다 (manual_trigger 제외).
        sequential ID (node_1, node_2, ...) 사용으로 기존 에디터 ID 체계와 호환.

        Args:
            plan: WorkflowPlanner 계획
            start_id: 시작 노드 번호 (기존 노드와 ID 충돌 방지)

        Returns:
            (nodes, edges) 튜플
        """
        self._seq_counter = start_id
        self._use_sequential_ids = True

        nodes: List[dict] = []
        edges: List[dict] = []

        steps = plan.get("steps", [])
        if not steps:
            return nodes, edges

        # 첫 노드를 시작으로 하여 steps 변환
        first_step = steps[0]
        first_id = self._uuid()
        first_data = {
            "label": first_step.get("label", first_step.get("type", "?")),
            "type": first_step.get("type", "log"),
            "params": first_step.get("params", {}),
        }
        nodes.append({
            "id": first_id,
            "type": "action",
            "position": {"x": self.X_CENTER, "y": 0},
            "data": first_data,
        })

        if len(steps) > 1:
            prev_id = first_id
            y_offset = self.Y_SPACING
            for step in steps[1:]:
                node_type = step.get("type", "log")
                node_id = self._uuid()
                node_data = {
                    "label": step.get("label", node_type),
                    "type": node_type,
                    "params": step.get("params", {}),
                }
                nodes.append({
                    "id": node_id,
                    "type": "action",
                    "position": {"x": self.X_CENTER, "y": y_offset},
                    "data": node_data,
                })
                edges.append({
                    "id": f"edge_{prev_id}_{node_id}",
                    "source": prev_id,
                    "target": node_id,
                })
                prev_id = node_id
                y_offset += self.Y_SPACING

        self._use_sequential_ids = False
        return nodes, edges

    def _uuid(self) -> str:
        if getattr(self, '_use_sequential_ids', False):
            nid = f"node_{self._seq_counter}"
            self._seq_counter += 1
            return nid
        return str(uuid.uuid4())
