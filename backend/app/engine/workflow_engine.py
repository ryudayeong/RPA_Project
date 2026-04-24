import os
import asyncio
import logging
import random
import traceback
from datetime import datetime, timedelta
from .browser import BrowserManager
from .resolver import VariableResolver
from .runner import run_node
from .self_healing import SelfHealingSelector

from database import SessionLocal, ExecutionLog, Execution, Workflow

logger = logging.getLogger("rpa.engine")

# ── 엔진 설정 상수 ──
DEFAULT_NODE_TIMEOUT_SEC = 60          # 노드 기본 타임아웃
DEFAULT_GLOBAL_TIMEOUT_SEC = 600       # 전체 실행 기본 타임아웃
DEFAULT_RETRY_COUNT = 0                # 기본 재시도 횟수

# ── Exponential Backoff 설정 ──
RETRY_BASE_DELAY_SEC = 1.0            # 첫 재시도 기본 대기 시간
RETRY_MAX_DELAY_SEC = 30.0            # 최대 대기 시간 (캡)
RETRY_BACKOFF_FACTOR = 2.0            # 지수 증가 배율
RETRY_JITTER_RATIO = 0.25             # 지터 비율 (±25%)

# ── 영구적 에러 패턴 (재시도 불필요) ──
PERMANENT_ERROR_PATTERNS = [
    "manual_trigger 시작 노드가 없습니다",
    "지원하지 않는 노드 타입",
    "unsupported node type",
    "invalid selector syntax",
    "셀렉터 구문 오류",
    "파라미터 누락",
    "missing required parameter",
    "expression evaluation error",
    "조건식 평가 오류",
]


def _calculate_backoff(attempt: int) -> float:
    """
    Exponential backoff with jitter 계산.

    delay = min(base * factor^attempt, max_delay) ± jitter
    attempt=0: ~1s, attempt=1: ~2s, attempt=2: ~4s, attempt=3: ~8s, ...
    """
    delay = min(
        RETRY_BASE_DELAY_SEC * (RETRY_BACKOFF_FACTOR ** attempt),
        RETRY_MAX_DELAY_SEC,
    )
    jitter = delay * RETRY_JITTER_RATIO
    delay += random.uniform(-jitter, jitter)
    return max(0.1, delay)  # 최소 0.1초


def _is_permanent_error(error: Exception) -> bool:
    """재시도해도 해결되지 않는 영구적 에러인지 판별."""
    error_str = str(error).lower()
    for pattern in PERMANENT_ERROR_PATTERNS:
        if pattern.lower() in error_str:
            return True
    # TypeError, ValueError 등 프로그래밍 오류는 영구적
    if isinstance(error, (TypeError, ValueError, KeyError, AttributeError)):
        return True
    return False


def _is_transient_error(error: Exception) -> bool:
    """일시적(재시도 가능한) 에러인지 판별."""
    error_str = str(error).lower()
    transient_patterns = [
        "timeout", "타임아웃",
        "network", "net::", "err_connection",
        "navigation failed", "page crashed",
        "target closed", "browser disconnected",
        "protocol error", "session closed",
        "waiting for locator", "찾지 못",
    ]
    for pattern in transient_patterns:
        if pattern in error_str:
            return True
    if isinstance(error, (asyncio.TimeoutError, TimeoutError, ConnectionError, OSError)):
        return True
    return False


class CancelledError(Exception):
    """사용자 취소 시 발생하는 예외."""
    pass


def _print(msg: str):
    """엔진 로그 (구조화 로깅)"""
    logger.info(msg)


class WorkflowEngine:
    """
    워크플로우 실행 엔진 (Enterprise Edition)

    지원 기능:
    - 노드별 타임아웃 및 재시도
    - 전체 실행 타임아웃
    - 에러 시 스크린샷 캡처
    - 노드 실행 시간 측정
    - continue_on_error 옵션
    - 중첩 루프/조건 지원
    - 실행 메트릭 수집
    """

    def __init__(self, execution_id: str, definition: dict):
        self.execution_id = execution_id
        self.definition = definition
        self.context = {}
        self.resolver = VariableResolver(self.context)
        self.db = None  # execute() 내부에서 생성 (스레드 안전)
        self.nodes = {n["id"]: n for n in definition.get("nodes", [])}
        self.edges = definition.get("edges", [])
        self.completed_nodes = 0
        self.total_nodes = len(self.nodes)

        # ── Self-Healing 엔진 ──
        self._self_healer = self._init_self_healer()

        # ── 취소 이벤트 (browser.py에서 주입) ──
        self._cancel_event = None

        # ── 실행 메트릭 ──
        self._start_time: datetime | None = None
        self._node_timings: list[dict] = []
        self._errors: list[dict] = []
        self._healed_selectors: list[dict] = []  # Self-Healing 이력
        self._global_timeout = int(
            os.getenv("AGENT_MAX_EXECUTION_SECONDS", str(DEFAULT_GLOBAL_TIMEOUT_SEC))
        )

        # ── 스텝 스크린샷 설정 ──
        self._enable_step_screenshots = os.getenv(
            "ENABLE_STEP_SCREENSHOTS", "false"
        ).lower() in ("true", "1", "yes")
        self._step_counter = 0

    # ──────────────────────────────────────────────
    #  Self-Healing 초기화
    # ──────────────────────────────────────────────

    def _init_self_healer(self) -> SelfHealingSelector:
        """LLM 클라이언트가 사용 가능하면 연결, 아니면 규칙 기반만 사용."""
        llm_client = None
        try:
            from backend.app.agent.llm_client import get_llm_client
            from backend.app.agent.config import GROQ_API_KEY, LLM_MODE
            if LLM_MODE == "GROQ" and GROQ_API_KEY:
                llm_client = get_llm_client()
                _print("[SelfHealing] LLM 클라이언트 연결 (Groq)")
            elif LLM_MODE == "INTERNAL":
                llm_client = get_llm_client()
                _print("[SelfHealing] LLM 클라이언트 연결 (Internal)")
        except Exception as e:
            _print(f"[SelfHealing] LLM 클라이언트 없이 규칙 기반 모드로 동작: {e}")
        return SelfHealingSelector(llm_client=llm_client)

    # ──────────────────────────────────────────────
    #  DB 로깅 / 진행률
    # ──────────────────────────────────────────────

    async def log(self, node_id: str, level: str, message: str = "", details: dict = None):
        try:
            new_log = ExecutionLog(
                execution_id=self.execution_id,
                node_id=node_id,
                level=level,
                message=message or "",
                details=details,
                timestamp=datetime.utcnow(),
            )
            self.db.add(new_log)
            self.db.commit()
        except Exception as e:
            _print(f"[DB LOG ERROR] {e}")
            try:
                self.db.rollback()
            except Exception:
                pass

    def _update_progress(self):
        try:
            execution = (
                self.db.query(Execution)
                .filter(Execution.id == self.execution_id)
                .first()
            )
            if execution:
                self.completed_nodes += 1
                execution.progress = {
                    "total_nodes": self.total_nodes,
                    "completed_nodes": self.completed_nodes,
                }
                self.db.commit()
        except Exception as e:
            _print(f"[PROGRESS ERROR] {e}")
            try:
                self.db.rollback()
            except Exception:
                pass

    # ──────────────────────────────────────────────
    #  엣지 / 다음 노드 탐색
    # ──────────────────────────────────────────────

    def _get_edges_from(self, node_id: str, source_handle: str = None):
        results = []
        for e in self.edges:
            if e["source"] == node_id:
                if source_handle is None or e.get("sourceHandle") == source_handle:
                    results.append(e)
        return results

    def _get_next_node(self, node_id: str, source_handle: str = None):
        edges = self._get_edges_from(node_id, source_handle)
        if edges:
            target_id = edges[0]["target"]
            return self.nodes.get(target_id)
        return None

    def _get_body_start(self, loop_node_id: str):
        return self._get_next_node(loop_node_id, "loop_body")

    # ──────────────────────────────────────────────
    #  타임아웃 검사
    # ──────────────────────────────────────────────

    def _check_global_timeout(self):
        """전체 실행 타임아웃 및 취소 확인."""
        # 취소 요청 확인
        if self._cancel_event and self._cancel_event.is_set():
            raise CancelledError("사용자에 의해 실행이 취소되었습니다")

        if self._start_time:
            elapsed = (datetime.utcnow() - self._start_time).total_seconds()
            if elapsed > self._global_timeout:
                raise TimeoutError(
                    f"전체 실행 타임아웃 초과: {elapsed:.0f}s > {self._global_timeout}s"
                )

    # ──────────────────────────────────────────────
    #  에러 시 스크린샷
    # ──────────────────────────────────────────────

    async def _capture_error_screenshot(self, page, node_id: str, node_type: str):
        """노드 실행 실패 시 스크린샷 저장 (디버깅용)."""
        try:
            output_path = self.resolver.context.get("__output_path__", "")
            if not output_path:
                return None
            screenshot_dir = os.path.join(output_path, "_error_screenshots")
            os.makedirs(screenshot_dir, exist_ok=True)
            ts = datetime.utcnow().strftime("%H%M%S")
            filename = f"error_{node_type}_{node_id[:8]}_{ts}.png"
            filepath = os.path.join(screenshot_dir, filename)
            await page.screenshot(path=filepath, full_page=False)
            _print(f"[ERROR SCREENSHOT] {filepath}")
            return filepath
        except Exception:
            return None

    async def _capture_step_screenshot(self, page, node_id: str, node_type: str, step_num: int):
        """각 노드 실행 후 자동 스크린샷 저장 (실시간 모니터링용)."""
        try:
            output_path = self.resolver.context.get("__output_path__", "")
            if not output_path:
                return None
            screenshot_dir = os.path.join(output_path, "_steps")
            os.makedirs(screenshot_dir, exist_ok=True)
            filename = f"step_{step_num:03d}_{node_type}_{node_id[:8]}.png"
            filepath = os.path.join(screenshot_dir, filename)
            await page.screenshot(path=filepath, full_page=False)
            return filepath
        except Exception:
            return None

    # ──────────────────────────────────────────────
    #  단일 노드 실행 (재시도 + 타임아웃)
    # ──────────────────────────────────────────────

    async def _execute_node(self, node, page):
        node_id = node["id"]
        node_type = node["type"]
        node_label = node.get("data", {}).get("label", node_type)
        params = node.get("data", {}).get("params", {})
        output_var = node.get("data", {}).get("outputVariable")

        # 노드별 설정 읽기
        node_config = node.get("data", {}).get("config", {})
        retry_count = int(node_config.get("retryCount", params.get("__retry", DEFAULT_RETRY_COUNT)))
        node_timeout = int(node_config.get("timeout", params.get("__timeout", DEFAULT_NODE_TIMEOUT_SEC)))
        continue_on_error = node_config.get("continueOnError", params.get("__continue_on_error", False))
        if isinstance(continue_on_error, str):
            continue_on_error = continue_on_error.lower() in ("true", "1", "yes")

        # 전체 타임아웃 확인
        self._check_global_timeout()

        _print(f">> [{node_id[:8]}] {node_type} | {node_label} | params={list(params.keys())}")
        await self.log(node_id, "info", f"{node_label} 실행 시작", details={"type": node_type, "params": params})

        last_error = None
        for attempt in range(retry_count + 1):
            node_start = datetime.utcnow()
            try:
                # iframe 내부 실행: iframe enter 후 후속 노드는 iframe의 Frame 객체 사용
                # iframe 자체는 항상 메인 page에서 실행 (iframe 진입/이탈 처리)
                active_page = page
                # 원본 page 참조 저장 (iframe 안에서 keyboard 등 사용 시 필요)
                self.resolver.context["__original_page__"] = page
                if node_type != "iframe" and "__iframe_frame__" in self.resolver.context:
                    active_page = self.resolver.context["__iframe_frame__"]

                # 타임아웃 적용
                result = await asyncio.wait_for(
                    run_node(node_type, active_page, params, self.resolver),
                    timeout=node_timeout,
                )

                # 실행 시간 기록
                elapsed_ms = int((datetime.utcnow() - node_start).total_seconds() * 1000)
                self._node_timings.append({
                    "node_id": node_id,
                    "type": node_type,
                    "label": node_label,
                    "elapsed_ms": elapsed_ms,
                    "attempt": attempt + 1,
                })

                # output 변수 저장
                if output_var and result:
                    value = result.get("data") or result.get("file_path") or result.get("items")
                    if value is not None:
                        self.resolver.context[output_var] = value

                _print(f"[OK] [{node_id[:8]}] {node_type} ({elapsed_ms}ms)")
                await self.log(node_id, "info", f"{node_label} 완료 ({elapsed_ms}ms)", details=result)

                # 스텝 스크린샷 캡처 (모니터링용)
                if self._enable_step_screenshots and node_type not in ("manual_trigger", "condition", "loop", "log"):
                    self._step_counter += 1
                    ss_path = await self._capture_step_screenshot(page, node_id, node_type, self._step_counter)
                    if ss_path:
                        ss_filename = os.path.basename(ss_path)
                        await self.log(node_id, "info", f"Step {self._step_counter} 스크린샷", details={
                            "screenshot_url": f"/api/agent/executions/{self.execution_id}/screenshots/{ss_filename}",
                        })

                self._update_progress()
                return result

            except asyncio.TimeoutError:
                elapsed_ms = int((datetime.utcnow() - node_start).total_seconds() * 1000)
                last_error = TimeoutError(f"노드 타임아웃: {node_timeout}s 초과")
                err_msg = f"[TIMEOUT] [{node_id[:8]}] {node_type} ({elapsed_ms}ms, attempt {attempt + 1}/{retry_count + 1})"
                _print(err_msg)
                await self.log(node_id, "warn", err_msg)

                # 타임아웃은 일시적 에러 → backoff 후 재시도
                if attempt < retry_count:
                    backoff_delay = _calculate_backoff(attempt)
                    await self.log(node_id, "warn",
                        f"타임아웃 재시도 {attempt + 1}/{retry_count} "
                        f"({backoff_delay:.1f}s 후)")
                    await asyncio.sleep(backoff_delay)

            except Exception as e:
                elapsed_ms = int((datetime.utcnow() - node_start).total_seconds() * 1000)
                last_error = e

                # ── Self-Healing 시도 (셀렉터 기반 노드에서 요소를 못 찾았을 때) ──
                selector = params.get("selector", "")
                is_selector_error = selector and (
                    "selector" in str(e).lower()
                    or "찾지 못" in str(e)
                    or "TimeoutError" in type(e).__name__
                    or "could not find" in str(e).lower()
                    or "waiting for locator" in str(e).lower()
                    or "클릭 실패" in str(e)
                )

                if is_selector_error and node_type in (
                    "click", "text_input", "text_extract", "hover",
                    "scroll", "select_option", "element_exists"
                ):
                    try:
                        healed_selector = await self._try_self_heal(
                            page, selector, node_type, node_label, node_id
                        )
                        if healed_selector:
                            # 복구된 셀렉터로 파라미터 교체 후 재실행
                            params["selector"] = healed_selector
                            await self.log(node_id, "info",
                                f"[Self-Healing] 셀렉터 복구됨: '{selector}' → '{healed_selector}'")

                            node_start = datetime.utcnow()
                            result = await asyncio.wait_for(
                                run_node(node_type, active_page, params, self.resolver),
                                timeout=node_timeout,
                            )
                            elapsed_ms = int((datetime.utcnow() - node_start).total_seconds() * 1000)
                            self._node_timings.append({
                                "node_id": node_id, "type": node_type,
                                "label": node_label, "elapsed_ms": elapsed_ms,
                                "attempt": attempt + 1, "healed": True,
                            })

                            if output_var and result:
                                value = result.get("data") or result.get("file_path") or result.get("items")
                                if value is not None:
                                    self.resolver.context[output_var] = value

                            _print(f"[OK/HEALED] [{node_id[:8]}] {node_type} ({elapsed_ms}ms)")
                            await self.log(node_id, "info",
                                f"{node_label} 완료 (Self-Healing, {elapsed_ms}ms)", details=result)

                            # 스텝 스크린샷 (Self-Healing 후)
                            if self._enable_step_screenshots:
                                self._step_counter += 1
                                ss_path = await self._capture_step_screenshot(page, node_id, node_type, self._step_counter)
                                if ss_path:
                                    ss_filename = os.path.basename(ss_path)
                                    await self.log(node_id, "info", f"Step {self._step_counter} 스크린샷", details={
                                        "screenshot_url": f"/api/agent/executions/{self.execution_id}/screenshots/{ss_filename}",
                                    })

                            self._update_progress()
                            return result
                    except Exception as heal_err:
                        _print(f"[Self-Healing FAIL] {heal_err}")

                err_msg = f"[RETRY {attempt + 1}/{retry_count + 1}] [{node_id[:8]}] {node_type}: {e}"
                _print(err_msg)

                # 영구적 에러면 재시도 즉시 중단
                if _is_permanent_error(e):
                    _print(f"[PERMANENT ERROR] 재시도 불필요: {type(e).__name__}")
                    await self.log(node_id, "warn",
                        f"영구적 오류로 재시도 중단: {str(e)[:200]}")
                    break

                if attempt < retry_count:
                    backoff_delay = _calculate_backoff(attempt)
                    is_transient = _is_transient_error(e)
                    retry_reason = "일시적 오류" if is_transient else "오류"
                    await self.log(node_id, "warn",
                        f"재시도 {attempt + 1}/{retry_count} ({retry_reason}, "
                        f"{backoff_delay:.1f}s 후): {str(e)[:200]}")
                    await asyncio.sleep(backoff_delay)

        # 모든 재시도 실패
        err_detail = traceback.format_exc()
        error_msg = f"{node_label} ({node_type}) 실패: {last_error}"
        _print(f"[FAIL] [{node_id[:8]}] {error_msg}")

        self._errors.append({
            "node_id": node_id,
            "type": node_type,
            "label": node_label,
            "error": str(last_error),
        })

        # 에러 스크린샷
        screenshot_path = await self._capture_error_screenshot(page, node_id, node_type)
        error_details = {"traceback": err_detail}
        if screenshot_path:
            error_details["error_screenshot"] = screenshot_path

        await self.log(node_id, "error", error_msg, details=error_details)

        # 실패 노드 ID 기록
        try:
            execution = self.db.query(Execution).filter(Execution.id == self.execution_id).first()
            if execution:
                execution.current_node_id = node_id
                self.db.commit()
        except Exception:
            pass

        if continue_on_error:
            _print(f"[SKIP] continue_on_error=true, 다음 노드로 진행")
            await self.log(node_id, "warn", "오류 무시하고 계속 진행 (continue_on_error)")
            self._update_progress()
            return {"status": "error_skipped", "error": str(last_error)}

        raise last_error

    # ──────────────────────────────────────────────
    #  체인 실행 (순차 / 조건 / 반복)
    # ──────────────────────────────────────────────

    async def _execute_chain(self, start_node, page, stop_at_node_id: str = None):
        current = start_node
        while current:
            self._check_global_timeout()

            if stop_at_node_id and current["id"] == stop_at_node_id:
                break

            node_type = current["type"]

            if node_type == "manual_trigger":
                self._update_progress()
                current = self._get_next_node(current["id"])
                continue

            if node_type == "condition":
                current = await self._handle_condition(current, page)
                continue

            if node_type == "loop":
                current = await self._handle_loop(current, page)
                continue

            await self._execute_node(current, page)
            current = self._get_next_node(current["id"])

    async def _handle_condition(self, node, page):
        result = await self._execute_node(node, page)
        condition_result = result.get("result", False) if result else False

        if condition_result:
            next_node = self._get_next_node(node["id"], "true")
        else:
            next_node = self._get_next_node(node["id"], "false")

        if not next_node:
            next_node = self._get_next_node(node["id"])

        return next_node

    async def _handle_loop(self, node, page):
        node_id = node["id"]
        params = node.get("data", {}).get("params", {})

        result = await self._execute_node(node, page)
        items = result.get("items", []) if result else []
        item_var = result.get("item_variable", "currentItem") if result else "currentItem"
        index_var = result.get("index_variable", "loopIndex") if result else "loopIndex"

        max_iterations = min(len(items), 1000)
        body_start = self._get_body_start(node_id)

        _print(f"[LOOP] {node_id[:8]}: {max_iterations} iterations")
        await self.log(node_id, "info", f"반복 시작: 총 {max_iterations}회")

        success_count = 0
        error_count = 0

        for i in range(max_iterations):
            self._check_global_timeout()

            self.resolver.context[item_var] = items[i]
            self.resolver.context[index_var] = i
            self.resolver.context["__loop_total__"] = max_iterations
            self.resolver.context["__loop_current__"] = i + 1

            if i % 10 == 0 or i == max_iterations - 1:
                await self.log(node_id, "info", f"반복 {i + 1}/{max_iterations}")

            if body_start:
                try:
                    await self._execute_chain(body_start, page, stop_at_node_id=node_id)
                    success_count += 1
                except Exception as e:
                    error_count += 1
                    await self.log(node_id, "warn", f"반복 {i + 1} 오류 스킵: {str(e)[:200]}")
                    continue

        await self.log(node_id, "info",
                       f"반복 완료: 성공 {success_count}, 실패 {error_count}, 총 {max_iterations}")
        return self._get_next_node(node_id, "loop_done")

    # ──────────────────────────────────────────────
    #  Self-Healing 실행
    # ──────────────────────────────────────────────

    async def _try_self_heal(
        self, page, selector: str, node_type: str, node_label: str, node_id: str
    ) -> str | None:
        """
        셀렉터 실패 시 Self-Healing 시도.
        성공하면 복구된 셀렉터 문자열 반환, 실패하면 None.
        """
        _print(f"[Self-Healing] 시작: '{selector}' (node={node_label})")
        await self.log(node_id, "warn",
            f"[Self-Healing] 셀렉터 '{selector}' 실패, 자동 복구 시도 중...",
            details={"original_selector": selector, "node_type": node_type})

        try:
            # 이전 복구 이력 확인 (캐시)
            cached = SelfHealingSelector.find_previous_heal(selector, page.url)
            if cached:
                locator = page.locator(cached).first
                count = await locator.count()
                if count > 0:
                    _print(f"[Self-Healing] 캐시 히트: '{cached}'")
                    self._healed_selectors.append({
                        "node_id": node_id, "original": selector,
                        "healed": cached, "method": "cache",
                    })
                    return cached

            # Self-Healing 엔진 호출
            _, healed_selector, was_healed = await self._self_healer.find_element(
                page, selector,
                purpose=f"{node_label} ({node_type})",
                timeout=10000,
            )

            if was_healed:
                self._healed_selectors.append({
                    "node_id": node_id, "original": selector,
                    "healed": healed_selector, "method": "auto",
                })
                # Self-Healing 로그를 DB에도 기록
                for entry in self._self_healer.heal_log:
                    await self.log(node_id, entry["level"],
                        f"[Self-Healing] {entry['message']}", details=entry.get("details"))

                return healed_selector

        except Exception as e:
            _print(f"[Self-Healing] 복구 실패: {e}")
            await self.log(node_id, "warn", f"[Self-Healing] 복구 실패: {str(e)[:200]}")

        return None

    # ──────────────────────────────────────────────
    #  메트릭 요약
    # ──────────────────────────────────────────────

    def _build_metrics(self) -> dict:
        """실행 완료 후 메트릭 요약 생성."""
        total_ms = int((datetime.utcnow() - self._start_time).total_seconds() * 1000) if self._start_time else 0
        slowest = max(self._node_timings, key=lambda x: x["elapsed_ms"]) if self._node_timings else None

        # 재시도가 발생한 노드 수 계산
        retried_nodes = [t for t in self._node_timings if t.get("attempt", 1) > 1]

        return {
            "total_elapsed_ms": total_ms,
            "nodes_executed": len(self._node_timings),
            "errors": len(self._errors),
            "retried_nodes": len(retried_nodes),
            "slowest_node": slowest,
            "error_details": self._errors if self._errors else None,
            "self_healing": {
                "healed_count": len(self._healed_selectors),
                "details": self._healed_selectors if self._healed_selectors else None,
            },
        }

    # ──────────────────────────────────────────────
    #  메인 실행
    # ──────────────────────────────────────────────

    async def execute(self):
        pw = None
        browser = None
        context = None
        page = None

        BrowserManager.get_semaphore().acquire()
        try:
            self.db = SessionLocal()
            self._start_time = datetime.utcnow()

            pw, browser, context = await BrowserManager.create_context()
            page = await context.new_page()

            # 페이지 기본 설정
            page.set_default_timeout(30000)
            page.set_default_navigation_timeout(60000)

            execution = (
                self.db.query(Execution)
                .filter(Execution.id == self.execution_id)
                .first()
            )
            if execution:
                execution.status = "running"
                execution.started_at = datetime.utcnow()
                self.db.commit()
                output_path = execution.output_path or ""
                if output_path:
                    os.makedirs(output_path, exist_ok=True)
                self.resolver.context["__output_path__"] = output_path
                # 워크플로우 변수 초기화 (Workflow.variables에서 로드)
                try:
                    workflow = (
                        self.db.query(Workflow)
                        .filter(Workflow.id == execution.workflow_id)
                        .first()
                    )
                    if workflow and workflow.variables:
                        # __attached_file_*, __upload_dir__ 등 엔진 예약 키는 보존
                        _reserved = {"__output_path__", "__upload_dir__"}
                        for k, v in workflow.variables.items():
                            if k.startswith("__attached_file_") or k in _reserved:
                                continue  # 이미 주입된 엔진 예약 변수는 덮어쓰지 않음
                            self.resolver.context[k] = v
                except Exception as var_err:
                    _print(f"[WARN] 변수 로드 실패: {var_err}")

            # 시작 노드 탐색
            start_node = None
            for n in self.nodes.values():
                if n["type"] == "manual_trigger":
                    start_node = n
                    break

            if not start_node:
                raise Exception("manual_trigger 시작 노드가 없습니다")

            _print(f"=== 워크플로우 실행 시작 (노드 {self.total_nodes}개, 타임아웃 {self._global_timeout}s) ===")
            await self.log("system", "info", f"워크플로우 실행 시작 ({self.total_nodes}개 노드)")

            await self._execute_chain(start_node, page)

            # 성공 완료
            metrics = self._build_metrics()
            _print(f"=== 실행 완료 ({metrics['total_elapsed_ms']}ms, {metrics['nodes_executed']}노드) ===")

            if execution:
                execution.status = "success"
                execution.finished_at = datetime.utcnow()
                self.db.commit()

            await self.log("system", "info", "워크플로우 실행 완료", details=metrics)

        except CancelledError as ce:
            _print(f"[CANCELLED] {ce}")
            try:
                if self.db:
                    execution = (
                        self.db.query(Execution)
                        .filter(Execution.id == self.execution_id)
                        .first()
                    )
                    if execution:
                        execution.status = "cancelled"
                        execution.error_message = str(ce)
                        execution.finished_at = datetime.utcnow()
                        self.db.commit()
                    await self.log("system", "warn", f"실행 취소됨: {ce}",
                                   details=self._build_metrics())
            except Exception:
                pass

        except TimeoutError as te:
            _print(f"[TIMEOUT] {te}")
            try:
                if self.db:
                    execution = (
                        self.db.query(Execution)
                        .filter(Execution.id == self.execution_id)
                        .first()
                    )
                    if execution:
                        execution.status = "failed"
                        execution.error_message = f"타임아웃: {te}"
                        execution.finished_at = datetime.utcnow()
                        self.db.commit()
                    await self.log("system", "error", f"실행 타임아웃: {te}",
                                   details=self._build_metrics())
            except Exception:
                pass

        except Exception as e:
            _print(f"[FAIL] 실행 실패: {e}")
            try:
                if self.db:
                    execution = (
                        self.db.query(Execution)
                        .filter(Execution.id == self.execution_id)
                        .first()
                    )
                    if execution:
                        execution.status = "failed"
                        execution.error_message = str(e)[:500]
                        execution.finished_at = datetime.utcnow()
                        self.db.commit()
                    await self.log("system", "error", f"실행 실패: {str(e)[:300]}",
                                   details=self._build_metrics())
            except Exception as db_err:
                _print(f"[DB ERROR] {db_err}")

        finally:
            if self.db:
                try:
                    self.db.close()
                except Exception:
                    pass
            if page:
                try:
                    await page.close()
                except Exception:
                    pass
            await BrowserManager.cleanup(pw, browser, context)
            BrowserManager.get_semaphore().release()
