"""
AgentController -- 자연어 지시 -> 워크플로우 매칭/생성 -> 파라미터 확인 -> 실행 -> 실시간 로그

2-Phase 실행 프로토콜:
  Phase 1 (process_instruction): analyzing -> creating -> create_plan -> created -> extracted -> parameters_required (STOP)
  Phase 2 (execute_session):     executing -> started -> execution_log... -> done
"""

import json
import logging
import os
import re
import time
import uuid
import asyncio
import traceback
from datetime import datetime
from typing import AsyncGenerator, Dict, Any, List

from sqlalchemy.orm import Session

from .llm_client import BaseLLMClient

logger = logging.getLogger("rpa.agent.controller")
from .workflow_analyzer import build_workflow_summary, extract_parameters
from .config import (
    LLM_MODE,
    AGENT_MAX_EXECUTION_SECONDS,
    AGENT_POLL_INTERVAL_SECONDS,
    AGENT_CREATE_ENABLED,
    AGENT_CREATE_MAX_RETRIES,
)

# 자격증명으로 분류할 변수명 패턴
_CREDENTIAL_PATTERNS = re.compile(
    r"(password|passwd|pw|비밀번호|패스워드|secret|token|api_key|apikey|"
    r"id|user_?id|user_?name|아이디|계정|account|login|email|이메일)",
    re.IGNORECASE,
)

# instruction에서 자격증명 추출을 위한 패턴들
_CREDENTIAL_EXTRACT_PATTERNS = [
    # "아이디/비밀번호로 로그인" 또는 "xxx/yyy로 로그인"
    re.compile(r'(\S+)\s*/\s*(\S+)\s*(?:로|으로)\s*로그인', re.IGNORECASE),
    # "아이디: xxx, 비밀번호: yyy" 또는 "아이디:xxx 비밀번호:yyy"
    re.compile(r'아이디\s*[:：]\s*(\S+)\s*[,\s]\s*비밀번호\s*[:：]\s*(\S+)', re.IGNORECASE),
    # "id: xxx pw: yyy" 또는 "id:xxx password:yyy"
    re.compile(r'(?:id|아이디)\s*[:：]\s*(\S+)\s*[,\s]\s*(?:pw|password|비밀번호)\s*[:：]\s*(\S+)', re.IGNORECASE),
    # "아이디 xxx 비밀번호 yyy"
    re.compile(r'아이디\s+(\S+)\s+비밀번호\s+(\S+)', re.IGNORECASE),
]

# 비밀번호 계열 변수명 패턴
_PASSWORD_VAR_PATTERN = re.compile(r"(password|passwd|pw|비밀번호|패스워드|secret)", re.IGNORECASE)
# 아이디 계열 변수명 패턴
_ID_VAR_PATTERN = re.compile(r"(id|user_?id|user_?name|아이디|계정|account|login)", re.IGNORECASE)
# 이메일 주소 패턴 (instruction에서 추출용)
_EMAIL_REGEX = re.compile(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}')
# 수신자/이메일 관련 변수명 패턴
_RECIPIENT_VAR_PATTERN = re.compile(
    r"(recipient|receiver|to_?email|send_?to|받는\s*사람|수신|mail_?to)",
    re.IGNORECASE,
)


class AgentController:
    def __init__(self, db: Session, user, llm_client: BaseLLMClient):
        self.db = db
        self.user = user
        self.llm = llm_client

    # ═══════════════════════════════════════════
    # Phase 1: 워크플로우 생성 + 파라미터 확인 요청
    # ═══════════════════════════════════════════

    async def process_instruction(self, instruction: str, attached_files=None, upload_dir=None) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Phase 1: 워크플로우를 생성하고 파라미터를 추출한 뒤 parameters_required 이벤트에서 멈춘다.
        사용자가 파라미터를 확인/수정한 후 execute_session()으로 Phase 2를 시작한다.
        """
        import database

        session_id = str(uuid.uuid4())
        agent_log = []

        def _log(step: str, message: str, data: dict = None):
            entry = {"step": step, "message": message, "timestamp": datetime.utcnow().isoformat()}
            if data:
                entry["data"] = data
            agent_log.append(entry)

        # DB에 AgentSession 생성
        session = database.AgentSession(
            id=session_id,
            user_id=self.user.id,
            instruction=instruction,
            status="processing",
            llm_mode=LLM_MODE,
            llm_model=getattr(self.llm, 'model', ''),
            attached_files=attached_files or [],
            upload_dir=upload_dir or "",
        )
        self.db.add(session)
        self.db.commit()

        try:
            # -- 1. analyzing --
            yield {"step": "analyzing", "message": f"지시 분석 중... (LLM: {getattr(self.llm, 'model', '?')})", "session_id": session_id}
            _log("analyzing", f"지시 분석 시작 (LLM: {getattr(self.llm, 'model', '?')})")

            # -- 1.5. 파일 정보를 LLM instruction에 보강 --
            # 현재 세션에 파일이 없고 지시문에 "첨부" 키워드가 있으면 이전 세션에서 파일 탐색
            if not attached_files and any(k in instruction for k in ["첨부", "파일", "업로드", "attach", "file"]):
                recent = (
                    self.db.query(database.AgentSession)
                    .filter(
                        database.AgentSession.user_id == self.user.id,
                        database.AgentSession.upload_dir.isnot(None),
                        database.AgentSession.upload_dir != "",
                    )
                    .order_by(database.AgentSession.created_at.desc())
                    .limit(5)
                    .all()
                )
                for prev in recent:
                    if prev.upload_dir and os.path.isdir(prev.upload_dir) and prev.attached_files:
                        files_exist = any(
                            os.path.isfile(os.path.join(prev.upload_dir, os.path.basename(f.get("name", ""))))
                            for f in prev.attached_files
                        )
                        if files_exist:
                            attached_files = prev.attached_files
                            upload_dir = prev.upload_dir
                            session.attached_files = attached_files
                            session.upload_dir = upload_dir
                            self.db.commit()
                            print(f"[process_instruction] 이전 세션 파일 재사용: {prev.id[:8]} -> {upload_dir}")
                            break

            llm_instruction = instruction
            if attached_files:
                file_list = ", ".join(f["name"] for f in attached_files)
                llm_instruction += f"\n\n[첨부 파일: {file_list}]"
                llm_instruction += "\n워크플로우에서 {{__attached_file_0}}, {{__attached_file_1}} 등으로 파일 경로 접근 가능"
                # 텍스트 파일 미리보기 (LLM 컨텍스트 보강)
                for f in attached_files:
                    ext = os.path.splitext(f["name"])[1].lower()
                    if ext in (".txt", ".csv", ".json") and f.get("size", 0) < 50000:
                        try:
                            with open(f["path"], "r", encoding="utf-8") as fh:
                                preview = fh.read(2000)
                            llm_instruction += f"\n\n[{f['name']} 미리보기]\n{preview}"
                        except Exception:
                            pass

            # -- 2. 워크플로우 자동 생성 --
            async for event in self._generate_workflow(llm_instruction, session, agent_log, _log):
                yield event

            if session.status == "create_failed":
                return

            matched_wf = None
            if session.matched_workflow_id:
                matched_wf = (
                    self.db.query(database.Workflow)
                    .filter(database.Workflow.id == session.matched_workflow_id)
                    .first()
                )

            if not matched_wf:
                yield {"step": "create_failed", "message": "생성된 워크플로우를 불러올 수 없습니다"}
                session.status = "create_failed"
                session.agent_log = agent_log
                self.db.commit()
                return

            # -- 3. extracting --
            extracted_params = {}
            if session.action_type == "create" and matched_wf.variables:
                extracted_params = dict(matched_wf.variables)
                yield {"step": "extracting", "message": "생성된 워크플로우의 변수를 적용합니다..."}
            else:
                yield {"step": "extracting", "message": "파라미터 추출 중..."}
                params_schema = extract_parameters(matched_wf.definition, matched_wf.variables)
                try:
                    raw_params = await self._extract_parameters(instruction, params_schema, matched_wf.name)
                    if isinstance(raw_params, dict) and "matched" not in raw_params:
                        extracted_params = raw_params
                except Exception as e:
                    _log("error", f"파라미터 추출 실패: {str(e)}")

            # -- 3.5. 자격증명 자동추출 --
            old_params = dict(extracted_params)
            extracted_params = self._prefill_credentials_from_instruction(
                instruction, extracted_params
            )
            # 자동 추출로 채워진 키 추적
            prefilled_keys = {
                k for k in extracted_params
                if old_params.get(k) in ("", None) and extracted_params[k] not in ("", None)
            }

            session.extracted_params = extracted_params
            self.db.commit()

            params_display = ", ".join(
                f"{k}={'****' if _PASSWORD_VAR_PATTERN.search(k) else v}"
                for k, v in extracted_params.items()
            ) if extracted_params else "(없음)"
            yield {
                "step": "extracted",
                "message": f"파라미터: {params_display}",
                "parameters": extracted_params,
            }
            _log("extracted", f"파라미터 추출 완료: {params_display}")

            # -- 4. parameters_required -- Phase 1 여기서 STOP
            variable_metadata = self._classify_variables(extracted_params, prefilled_keys)

            session.status = "parameters_required"
            session.agent_log = agent_log
            self.db.commit()

            yield {
                "step": "parameters_required",
                "message": "파라미터를 확인하고 실행해 주세요.",
                "session_id": session_id,
                "parameters": extracted_params,
                "variable_metadata": variable_metadata,
            }
            _log("parameters_required", "사용자 파라미터 확인 대기")

            # Phase 1 종료 — 여기서 SSE 스트림 끝남

        except Exception as e:
            err_msg = f"에이전트 오류: {str(e)}"
            _log("error", err_msg, {"traceback": traceback.format_exc()})
            session.status = "failed"
            session.agent_log = agent_log
            try:
                self.db.commit()
            except Exception:
                pass
            yield {"step": "error", "message": f"AI 진단: 처리 중 예기치 않은 오류가 발생했습니다. ({str(e)[:150]})"}

    # ═══════════════════════════════════════════
    # Phase 2: 사용자 확인 후 실행
    # ═══════════════════════════════════════════

    async def execute_session(
        self, session_id: str, confirmed_params: Dict[str, Any]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Phase 2: 사용자가 확인/수정한 파라미터로 워크플로우를 실행한다.
        """
        import database

        session = (
            self.db.query(database.AgentSession)
            .filter(
                database.AgentSession.id == session_id,
                database.AgentSession.user_id == self.user.id,
            )
            .first()
        )

        if not session:
            yield {"step": "error", "message": "세션을 찾을 수 없습니다."}
            return

        if session.status != "parameters_required":
            yield {"step": "error", "message": f"실행 가능한 상태가 아닙니다. (현재: {session.status})"}
            return

        agent_log = list(session.agent_log or [])

        def _log(step: str, message: str, data: dict = None):
            entry = {"step": step, "message": message, "timestamp": datetime.utcnow().isoformat()}
            if data:
                entry["data"] = data
            agent_log.append(entry)

        matched_wf = (
            self.db.query(database.Workflow)
            .filter(database.Workflow.id == session.matched_workflow_id)
            .first()
        )

        if not matched_wf:
            yield {"step": "error", "message": "워크플로우를 찾을 수 없습니다."}
            return

        try:
            # 확인된 파라미터 저장
            session.extracted_params = confirmed_params
            session.status = "executing"
            self.db.commit()

            yield {"step": "executing", "message": "워크플로우 실행 준비 중..."}

            from backend.app.engine.workflow_engine import WorkflowEngine
            from backend.app.engine.browser import run_engine_in_thread

            execution_id = str(uuid.uuid4())
            output_path = os.path.join(os.getcwd(), "output", execution_id)
            os.makedirs(output_path, exist_ok=True)

            new_execution = database.Execution(
                id=execution_id,
                workflow_id=matched_wf.id,
                workflow_name=matched_wf.name,
                status="pending",
                started_at=datetime.utcnow(),
                output_path=output_path,
                executed_by=self.user.id,
            )
            self.db.add(new_execution)
            self.db.commit()

            # 엔진 생성 + 파라미터 주입
            engine = WorkflowEngine(execution_id=execution_id, definition=matched_wf.definition)

            if matched_wf.variables:
                for k, v in matched_wf.variables.items():
                    engine.context[k] = v

            for k, v in confirmed_params.items():
                engine.context[k] = v

            # 첨부 파일 경로를 엔진 컨텍스트에 주입
            upload_dir = session.upload_dir
            print(f"[execute_session] session.upload_dir = '{upload_dir}'")

            # 현재 세션에 파일이 없으면 같은 사용자의 최근 세션에서 파일 탐색
            if (not upload_dir or not os.path.isdir(upload_dir)):
                recent = (
                    self.db.query(database.AgentSession)
                    .filter(
                        database.AgentSession.user_id == self.user.id,
                        database.AgentSession.upload_dir.isnot(None),
                        database.AgentSession.upload_dir != "",
                    )
                    .order_by(database.AgentSession.created_at.desc())
                    .limit(5)
                    .all()
                )
                for prev in recent:
                    if prev.upload_dir and os.path.isdir(prev.upload_dir):
                        files = [f for f in os.listdir(prev.upload_dir) if os.path.isfile(os.path.join(prev.upload_dir, f))]
                        if files:
                            upload_dir = prev.upload_dir
                            print(f"[execute_session] 이전 세션에서 업로드 파일 발견: {prev.id[:8]} -> {upload_dir}")
                            break

            if upload_dir and os.path.isdir(upload_dir):
                for i, fname in enumerate(sorted(os.listdir(upload_dir))):
                    fpath = os.path.join(upload_dir, fname)
                    if os.path.isfile(fpath):
                        engine.context[f"__attached_file_{i}"] = fpath
                        print(f"[execute_session] __attached_file_{i} = '{fpath}'")
                engine.context["__upload_dir__"] = upload_dir
                print(f"[execute_session] __upload_dir__ = '{upload_dir}'")
            else:
                print(f"[execute_session] WARNING: upload_dir 비어있거나 존재하지 않음!")

            # 별도 스레드에서 실행
            run_engine_in_thread(engine)

            session.execution_id = execution_id
            self.db.commit()

            # -- started --
            yield {
                "step": "started",
                "message": "워크플로우 실행 시작",
                "execution_id": execution_id,
            }
            _log("started", f"실행 ID: {execution_id}")

            # -- 실시간 실행 로그 폴링 --
            final_status = "failed"
            final_error = "실행 타임아웃"

            async for log_event in self._poll_execution_logs(execution_id, _log):
                yield log_event
                if log_event.get("step") == "done":
                    final_status = log_event.get("execution_status", "failed")
                    final_error = None

            # -- done (폴링에서 done이 나오지 않은 경우 = 타임아웃) --
            if final_status != "success" and final_error:
                session.status = "failed"
            else:
                session.status = "completed" if final_status == "success" else "failed"

            session.agent_log = agent_log
            session.finished_at = datetime.utcnow()
            self.db.commit()

        except Exception as e:
            err_msg = f"실행 오류: {str(e)}"
            _log("error", err_msg, {"traceback": traceback.format_exc()})
            session.status = "failed"
            session.agent_log = agent_log
            try:
                self.db.commit()
            except Exception:
                pass
            yield {"step": "error", "message": f"AI 진단: 실행 중 오류가 발생했습니다. ({str(e)[:150]})"}

    # ═══════════════════════════════════════════
    # 자격증명 자동추출
    # ═══════════════════════════════════════════

    def _prefill_credentials_from_instruction(
        self, instruction: str, variables: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        instruction에서 아이디/비밀번호/이메일 등을 감지하여
        빈 변수에 자동으로 채운다.

        Returns:
            업데이트된 variables dict
        """
        updated = dict(variables)

        # 1) 아이디/비밀번호 추출
        extracted_id = None
        extracted_pw = None

        for pattern in _CREDENTIAL_EXTRACT_PATTERNS:
            m = pattern.search(instruction)
            if m:
                extracted_id = m.group(1)
                extracted_pw = m.group(2)
                break

        # 2) 이메일 주소 추출 (instruction에서 모든 이메일 찾기)
        emails_in_instruction = _EMAIL_REGEX.findall(instruction)
        # 로그인 아이디로 사용된 이메일은 제외 (extracted_id가 이메일 형태일 수 있음)
        recipient_emails = [
            e for e in emails_in_instruction if e != extracted_id
        ]

        # 3) 빈 변수에 값 채우기
        for name, value in updated.items():
            if value not in ("", None):
                continue
            # 비밀번호 계열 변수
            if extracted_pw and _PASSWORD_VAR_PATTERN.search(name):
                updated[name] = extracted_pw
            # 아이디 계열 변수
            elif extracted_id and _ID_VAR_PATTERN.search(name):
                updated[name] = extracted_id
            # 수신자/이메일 변수에 추출된 이메일 채움
            elif recipient_emails and _RECIPIENT_VAR_PATTERN.search(name):
                updated[name] = recipient_emails[0]
            # 변수명에 email이 포함되고 credential이 아닌 경우
            elif (
                recipient_emails
                and re.search(r"email|이메일", name, re.IGNORECASE)
                and not _PASSWORD_VAR_PATTERN.search(name)
                and not _ID_VAR_PATTERN.search(name)
            ):
                updated[name] = recipient_emails[0]

        return updated

    # ═══════════════════════════════════════════
    # 변수 분류
    # ═══════════════════════════════════════════

    def _classify_variables(
        self, variables: Dict[str, Any], prefilled_keys: set = None
    ) -> List[Dict[str, Any]]:
        """
        변수를 자격증명/일반값으로 분류한다.
        prefilled_keys: 자동 추출로 채워진 변수 이름 집합
        """
        if not variables:
            return []
        if prefilled_keys is None:
            prefilled_keys = set()

        result = []
        for name, value in variables.items():
            is_credential = bool(_CREDENTIAL_PATTERNS.search(name))
            is_password = bool(_PASSWORD_VAR_PATTERN.search(name))
            is_empty = value in ("", None)

            # needs_input: 빈 값이면 항상 True, 자격증명이면서 비어있어도 True
            needs_input = is_empty

            # value source 추적
            if name in prefilled_keys:
                source = "auto_extracted"
            elif is_credential and is_empty:
                source = "empty"
            elif is_empty:
                source = "empty"
            else:
                source = "ai_generated"

            result.append({
                "name": name,
                "value": value if not is_password else "",
                "type": "credential" if is_credential else "general",
                "is_credential": is_credential,
                "is_password": is_password,
                "needs_input": needs_input,
                "prefilled": name in prefilled_keys,
                "source": source,
            })

        # 정렬: 자격증명(빈 값 우선) → 일반(빈 값 우선)
        result.sort(key=lambda x: (
            0 if x["is_credential"] else 1,
            0 if x["needs_input"] else 1,
        ))

        return result

    # ═══════════════════════════════════════════
    # 실행 로그 폴링 (공통 헬퍼)
    # ═══════════════════════════════════════════

    async def _poll_execution_logs(
        self, execution_id: str, _log
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        실행 로그를 DB에서 폴링하여 SSE 이벤트로 yield.
        실행 완료 시 done 이벤트를 yield하고 종료.
        """
        import database

        last_log_timestamp = datetime.utcnow()
        poll_start = datetime.utcnow()

        poll_db = database.SessionLocal()
        no_log_count = 0

        try:
            while True:
                elapsed = (datetime.utcnow() - poll_start).total_seconds()
                if elapsed > AGENT_MAX_EXECUTION_SECONDS:
                    _log("timeout", f"실행 타임아웃 ({AGENT_MAX_EXECUTION_SECONDS}초 초과)")
                    yield {
                        "step": "execution_log",
                        "message": f"실행 시간이 {AGENT_MAX_EXECUTION_SECONDS // 60}분을 초과하여 로그 스트리밍을 종료합니다.",
                        "log_level": "warn",
                    }
                    break

                try:
                    poll_db.expire_all()

                    new_logs = (
                        poll_db.query(database.ExecutionLog)
                        .filter(
                            database.ExecutionLog.execution_id == execution_id,
                            database.ExecutionLog.timestamp >= last_log_timestamp,
                        )
                        .order_by(database.ExecutionLog.timestamp.asc())
                        .all()
                    )

                    sent_count = 0
                    for log_entry in new_logs:
                        if log_entry.timestamp == last_log_timestamp and sent_count == 0:
                            continue
                        event = {
                            "step": "execution_log",
                            "message": log_entry.message,
                            "log_level": log_entry.level,
                            "node_id": log_entry.node_id,
                        }
                        # 스크린샷 URL이 details에 포함되어 있으면 SSE 이벤트에 추가
                        if log_entry.details and isinstance(log_entry.details, dict):
                            if "screenshot_url" in log_entry.details:
                                event["screenshot_url"] = log_entry.details["screenshot_url"]
                        yield event
                        _log("execution_log", log_entry.message)
                        last_log_timestamp = log_entry.timestamp
                        sent_count += 1

                    if sent_count > 0:
                        no_log_count = 0
                    else:
                        no_log_count += 1

                    if no_log_count > 0 and no_log_count % 30 == 0:
                        yield {
                            "step": "execution_log",
                            "message": f"실행 진행 중... ({int(elapsed)}초 경과)",
                            "log_level": "info",
                        }

                    # 실행 상태 확인
                    execution_row = (
                        poll_db.query(database.Execution)
                        .filter(database.Execution.id == execution_id)
                        .first()
                    )

                    if execution_row and execution_row.status in ("success", "failed"):
                        await asyncio.sleep(0.5)
                        poll_db.expire_all()
                        final_logs = (
                            poll_db.query(database.ExecutionLog)
                            .filter(
                                database.ExecutionLog.execution_id == execution_id,
                                database.ExecutionLog.timestamp > last_log_timestamp,
                            )
                            .order_by(database.ExecutionLog.timestamp.asc())
                            .all()
                        )
                        for log_entry in final_logs:
                            event = {
                                "step": "execution_log",
                                "message": log_entry.message,
                                "log_level": log_entry.level,
                                "node_id": log_entry.node_id,
                            }
                            if log_entry.details and isinstance(log_entry.details, dict):
                                if "screenshot_url" in log_entry.details:
                                    event["screenshot_url"] = log_entry.details["screenshot_url"]
                            yield event
                            _log("execution_log", log_entry.message)

                        final_status = execution_row.status
                        final_error = execution_row.error_message

                        done_message = (
                            "워크플로우 실행 완료 (성공)"
                            if final_status == "success"
                            else f"워크플로우 실행 실패: {final_error or '알 수 없는 오류'}"
                        )
                        yield {
                            "step": "done",
                            "message": done_message,
                            "execution_status": final_status,
                            "execution_id": execution_id,
                        }
                        return

                except Exception as poll_err:
                    _log("poll_error", f"로그 폴링 오류: {str(poll_err)}")

                await asyncio.sleep(AGENT_POLL_INTERVAL_SECONDS)
        finally:
            poll_db.close()

    # ═══════════════════════════════════════════
    # 워크플로우 자동 생성
    # ═══════════════════════════════════════════

    async def _generate_workflow(
        self,
        instruction: str,
        session,
        agent_log: list,
        _log,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        LLM으로 워크플로우를 생성한다.
        이벤트 흐름: creating -> create_plan -> created (또는 create_failed)
        """
        import database

        yield {
            "step": "creating",
            "message": "지시에 맞는 워크플로우를 생성합니다...",
        }
        _log("creating", "워크플로우 자동 생성 시작")

        yield {"step": "creating", "message": "AI가 워크플로우를 설계하고 있습니다...", "session_id": session.id}

        from .workflow_generator import WorkflowPlanner, WorkflowBuilder
        from .workflow_validator import WorkflowValidator

        planner = WorkflowPlanner()
        builder = WorkflowBuilder()
        validator = WorkflowValidator()

        # LLM으로 계획 생성 (재시도 포함)
        plan = None
        last_error = None

        for attempt in range(AGENT_CREATE_MAX_RETRIES + 1):
            try:
                plan = await planner.plan(instruction, self.llm, error_feedback=last_error)
                break
            except Exception as e:
                last_error = str(e)
                _log("create_retry", f"계획 생성 시도 {attempt + 1} 실패: {last_error}")
                if attempt < AGENT_CREATE_MAX_RETRIES:
                    await asyncio.sleep(2)
                    yield {
                        "step": "creating",
                        "message": f"재시도 중... ({attempt + 2}/{AGENT_CREATE_MAX_RETRIES + 1})",
                    }

        if not plan:
            session.status = "create_failed"
            session.agent_log = agent_log
            self.db.commit()
            yield {"step": "create_failed", "message": f"워크플로우 계획 생성 실패: {last_error}"}
            return

        # 계획 표시
        steps_labels = [s.get("label", s.get("type", "?")) for s in plan.get("steps", [])]
        yield {
            "step": "create_plan",
            "message": f"워크플로우 '{plan.get('name', '?')}' 설계 완료 ({len(steps_labels)}단계)",
            "plan": {
                "name": plan.get("name", "AI 생성 워크플로우"),
                "description": plan.get("description", ""),
                "steps": [
                    {"type": s.get("type", "?"), "label": s.get("label", s.get("type", "?"))}
                    for s in plan.get("steps", [])
                ],
            },
        }
        _log("create_plan", f"계획: {', '.join(steps_labels)}")

        # 첨부파일명 → {{__attached_file_N}} 변수 자동 교정
        if session.attached_files:
            self._fix_attached_file_refs(plan, session.attached_files)
            print(f"[AgentController] attached_files: {[f.get('name') for f in session.attached_files]}")
            print(f"[AgentController] upload_dir: {session.upload_dir}")

        # LLM이 variables에 __attached_file_N을 선언한 경우 제거 (엔진이 자동 주입)
        plan_vars = plan.get("variables", {})
        bad_keys = [k for k in plan_vars if k.startswith("__attached_file_") or k == "__upload_dir__"]
        for k in bad_keys:
            del plan_vars[k]
            print(f"[AgentController] variables에서 예약 키 제거: {k}")

        # Plan -> Definition 변환
        definition, variables = builder.build(plan)

        # 검증
        is_valid, errors = validator.validate(definition)

        if not is_valid:
            _log("create_validation_fail", f"검증 실패: {errors}")
            try:
                plan = await planner.plan(
                    instruction,
                    self.llm,
                    error_feedback=f"생성된 워크플로우 검증 오류: {'; '.join(errors)}. 문제를 수정해서 다시 생성하세요.",
                )
                definition, variables = builder.build(plan)
                is_valid, errors = validator.validate(definition)
            except Exception as e:
                _log("create_retry_fail", f"재생성 실패: {str(e)}")

        if not is_valid:
            session.status = "create_failed"
            session.agent_log = agent_log
            self.db.commit()
            yield {"step": "create_failed", "message": f"워크플로우 검증 실패: {'; '.join(errors[:3])}"}
            return

        # "AI Generated" 프로젝트 find-or-create
        project = self._get_or_create_ai_project()

        # 워크플로우 DB 저장
        workflow_name = plan.get("name", f"AI 생성: {instruction[:20]}")
        workflow_desc = plan.get("description", instruction)

        new_workflow = database.Workflow(
            id=str(uuid.uuid4()),
            project_id=project.id,
            name=workflow_name,
            description=workflow_desc,
            definition=definition,
            variables=variables,
        )
        self.db.add(new_workflow)
        self.db.commit()

        # 세션 업데이트
        session.action_type = "create"
        session.matched_workflow_id = new_workflow.id
        session.matched_workflow_name = workflow_name
        session.generated_definition = definition
        session.status = "created"
        self.db.commit()

        yield {
            "step": "created",
            "message": f"워크플로우 '{workflow_name}'이(가) 생성되었습니다!",
            "workflow_id": new_workflow.id,
            "workflow_name": workflow_name,
            "project_id": project.id,
        }
        _log("created", f"워크플로우 생성 완료: {workflow_name} (ID: {new_workflow.id})")

    @staticmethod
    def _fix_attached_file_refs(plan: dict, attached_files: list):
        """
        LLM이 file_upload 노드에 파일명을 직접 넣은 경우,
        {{__attached_file_N}} 변수로 자동 교정한다.
        또한 click+keyboard 패턴을 file_upload 노드로 자동 변환한다.
        """
        if not attached_files:
            return

        # 첨부파일명 → 인덱스 매핑 (정렬 순서 = 엔진 주입 순서)
        sorted_names = sorted(f["name"] for f in attached_files)
        name_to_var = {name: f"{{{{__attached_file_{i}}}}}" for i, name in enumerate(sorted_names)}
        first_var = list(name_to_var.values())[0] if name_to_var else ""

        def _fix_steps(steps: list):
            for i, step in enumerate(steps):
                if step.get("type") == "file_upload":
                    fp = step.get("params", {}).get("filePath", "")
                    # 이미 변수 참조면 스킵
                    if "{{__attached_file_" in fp:
                        continue
                    # 파일명 매칭
                    basename = fp.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
                    if basename in name_to_var:
                        step["params"]["filePath"] = name_to_var[basename]
                        print(f"[AgentController] 첨부파일 경로 자동 교정: '{fp}' → '{name_to_var[basename]}'")
                    elif len(name_to_var) == 1:
                        # 파일이 1개뿐이면 무조건 매핑
                        step["params"]["filePath"] = first_var
                        print(f"[AgentController] 첨부파일 경로 자동 교정 (단일 파일): '{fp}' → '{first_var}'")
                # 재귀: loop body, condition branches
                if "body" in step:
                    _fix_steps(step["body"])
                if "body_true" in step:
                    _fix_steps(step["body_true"])
                if "body_false" in step:
                    _fix_steps(step["body_false"])

        steps = plan.get("steps", [])
        _fix_steps(steps)

        _attach_kw = ["첨부", "파일 경로", "file path", "attach", "file_path", "file_attach"]

        # file_upload 노드가 이미 있으면:
        # 앞쪽 첨부 click의 셀렉터를 triggerSelector로 보존 (expect_file_chooser용)
        has_file_upload = any(s.get("type") == "file_upload" for s in steps)
        if has_file_upload:
            remove_indices = set()
            for i, step in enumerate(steps):
                if step.get("type") != "file_upload":
                    continue
                # 앞: 첨부 버튼 click → 셀렉터를 triggerSelector로 이동 후 wait
                for j in range(max(0, i - 3), i):
                    prev = steps[j]
                    prev_label = prev.get("label", "")
                    if prev.get("type") == "click" and any(k in prev_label for k in _attach_kw):
                        # 첨부 버튼 셀렉터를 file_upload의 triggerSelector로 보존
                        trigger_sel = prev.get("params", {}).get("selector", "")
                        if trigger_sel and "triggerSelector" not in step.get("params", {}):
                            step.setdefault("params", {})["triggerSelector"] = trigger_sel
                            print(f"[AgentController] 첨부 click 셀렉터→triggerSelector: '{trigger_sel}'")
                        prev["type"] = "wait"
                        prev["params"] = {"ms": 500}
                        prev["label"] = "파일 업로드 준비 대기"
                        print(f"[AgentController] 첨부 click→wait: '{prev_label}'")
                # 뒤: 파일 확정 Enter keyboard → 제거
                for j in range(i + 1, min(len(steps), i + 3)):
                    nxt = steps[j]
                    nxt_label = nxt.get("label", "")
                    if nxt.get("type") == "keyboard" and any(k in nxt_label for k in ["확정", "confirm"]):
                        nxt_key = nxt.get("params", {}).get("key", "")
                        if nxt_key == "Enter":
                            remove_indices.add(j)
                            print(f"[AgentController] 첨부 확정 Enter 제거: '{nxt_label}'")
            # 역순으로 제거
            for idx in sorted(remove_indices, reverse=True):
                steps.pop(idx)

        # file_upload 노드가 없으면 keyboard/click 패턴을 file_upload로 변환
        if not has_file_upload:
            for i, step in enumerate(steps):
                label = step.get("label", "")
                stype = step.get("type", "")
                if stype == "keyboard" and any(k in label for k in _attach_kw):
                    # 앞에 첨부 click이 있으면 그 셀렉터를 triggerSelector로 사용
                    trigger_sel = ""
                    if i > 0 and steps[i - 1].get("type") == "click" and any(k in steps[i - 1].get("label", "") for k in _attach_kw):
                        trigger_sel = steps[i - 1].get("params", {}).get("selector", "")
                        steps[i - 1]["type"] = "wait"
                        steps[i - 1]["params"] = {"ms": 500}
                        steps[i - 1]["label"] = "파일 업로드 준비 대기"
                    step["type"] = "file_upload"
                    step["label"] = "첨부 파일 업로드"
                    file_params = {
                        "selector": "input[type='file']",
                        "filePath": first_var,
                    }
                    if trigger_sel:
                        file_params["triggerSelector"] = trigger_sel
                    step["params"] = file_params
                    print(f"[AgentController] keyboard→file_upload 자동 변환: '{label}' trigger='{trigger_sel}'")
                    has_file_upload = True
                    break

            # 그래도 없으면 보내기 버튼 앞에 삽입
            if not has_file_upload and first_var:
                for i, step in enumerate(steps):
                    label = step.get("label", "")
                    if step.get("type") == "click" and any(k in label for k in ["보내기", "전송", "send"]):
                        # 앞에 첨부 관련 click이 있으면 triggerSelector로 사용
                        trigger_sel = ""
                        for j in range(max(0, i - 5), i):
                            pstep = steps[j]
                            if pstep.get("type") == "click" and any(k in pstep.get("label", "") for k in _attach_kw):
                                trigger_sel = pstep.get("params", {}).get("selector", "")
                                pstep["type"] = "wait"
                                pstep["params"] = {"ms": 500}
                                pstep["label"] = "파일 업로드 준비 대기"
                                break
                        file_params = {
                            "selector": "input[type='file']",
                            "filePath": first_var,
                        }
                        if trigger_sel:
                            file_params["triggerSelector"] = trigger_sel
                        steps.insert(i, {
                            "type": "file_upload",
                            "label": "첨부 파일 업로드",
                            "params": file_params,
                        })
                        print(f"[AgentController] file_upload 자동 삽입 (보내기 버튼 앞) trigger='{trigger_sel}'")
                        break

    def _get_or_create_ai_project(self):
        """'AI Generated' 프로젝트를 찾거나 생성한다."""
        import database

        project = (
            self.db.query(database.Project)
            .filter(
                database.Project.owner_id == self.user.id,
                database.Project.name == "AI Generated",
            )
            .first()
        )

        if not project:
            project = database.Project(
                id=str(uuid.uuid4()),
                name="AI Generated",
                description="AI Agent가 자동 생성한 워크플로우 모음",
                owner_id=self.user.id,
            )
            self.db.add(project)
            self.db.commit()

        return project

    # ═══════════════════════════════════════════
    # LLM 호출
    # ═══════════════════════════════════════════

    async def _match_workflow(self, instruction: str, summaries: list) -> dict:
        """LLM에 워크플로우 매칭 요청"""
        workflow_list = ""
        for i, s in enumerate(summaries, 1):
            params_str = ""
            if s["parameters"]:
                params_parts = []
                for p in s["parameters"]:
                    part = p["name"]
                    if "default" in p:
                        part += f"(기본값: {p['default']})"
                    params_parts.append(part)
                params_str = ", ".join(params_parts)

            workflow_list += (
                f"{i}. \"{s['name']}\" (ID: {s['id']})\n"
                f"   설명: {s['description'] or '(없음)'}\n"
                f"   노드: {', '.join(s['node_types'])}\n"
                f"   파라미터: {params_str or '(없음)'}\n\n"
            )

        messages = [
            {
                "role": "system",
                "content": (
                    "당신은 RPA 워크플로우 매칭 전문가입니다.\n"
                    "사용자의 자연어 지시와 워크플로우 목록을 비교하여 가장 적합한 것을 선택하세요.\n\n"
                    "반드시 아래 JSON 형식으로만 응답하세요 (다른 텍스트 금지):\n"
                    '{"matched": true/false, "workflow_id": "...", "confidence": "high/medium/low", "reasoning": "..."}\n\n'
                    "매칭 기준:\n"
                    "- 지시의 목적과 워크플로우의 기능이 일치하는지\n"
                    "- 워크플로우의 노드 타입이 지시를 수행하기에 적절한지\n"
                    "- 적합한 워크플로우가 없으면 matched: false"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"[워크플로우 목록]\n{workflow_list}\n"
                    f"[사용자 지시]\n\"{instruction}\""
                ),
            },
        ]

        t0 = time.monotonic()
        resp = await self.llm.chat(messages, temperature=0.1)
        logger.info(f"LLM match call: {time.monotonic() - t0:.2f}s")
        return self._parse_json_response(resp["content"])

    async def _extract_parameters(self, instruction: str, params_schema: list, workflow_name: str) -> dict:
        """LLM에 파라미터 추출 요청"""
        if not params_schema:
            return {}

        params_desc = ""
        for p in params_schema:
            default_info = f" (기본값: {p['default']})" if "default" in p else " (필수)"
            params_desc += f"- {p['name']}{default_info}\n"

        messages = [
            {
                "role": "system",
                "content": (
                    "당신은 자연어에서 파라미터를 추출하는 전문가입니다.\n"
                    "사용자의 지시문에서 워크플로우 실행에 필요한 파라미터 값을 추출하세요.\n\n"
                    "반드시 아래 JSON 형식으로만 응답하세요 (다른 텍스트 금지):\n"
                    '{"param_name": "value", ...}\n\n'
                    "규칙:\n"
                    "- 지시문에 명시된 값만 추출\n"
                    "- 숫자는 숫자 타입으로 (문자열 아님)\n"
                    "- 명시되지 않은 파라미터는 포함하지 마세요 (기본값이 사용됩니다)\n"
                    "- 추출할 파라미터가 없으면 빈 객체 {} 반환"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"[워크플로우] {workflow_name}\n\n"
                    f"[파라미터 목록]\n{params_desc}\n"
                    f"[사용자 지시]\n\"{instruction}\""
                ),
            },
        ]

        t0 = time.monotonic()
        resp = await self.llm.chat(messages, temperature=0.0)
        logger.info(f"LLM extract call: {time.monotonic() - t0:.2f}s")
        return self._parse_json_response(resp["content"])

    def _parse_json_response(self, text: str) -> dict:
        """LLM 응답에서 JSON 파싱 (마크다운 코드블록 처리 포함)"""
        text = text.strip()
        if "```" in text:
            match = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
            if match:
                text = match.group(1).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"matched": False, "reasoning": f"LLM 응답 파싱 실패: {text[:200]}"}
