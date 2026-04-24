"""
AI 기반 스마트 이메일 전송 실행기

사용자가 "누구에게 무슨 주제로 메일 보내줘" 하면 AI가 내용을 생성하고 파일을 첨부해서 발송.

기능:
  - LLM(Groq/Ollama)으로 이메일 제목·본문 자동 생성
  - 사용자 지시(topic)만으로 전문적인 이메일 작성
  - 파일 자동 첨부 (output 디렉토리, 변수 참조, 직접 경로)
  - HTML 스타일 이메일 생성
  - 직접 subject/body 지정 시 AI 생성 건너뜀

params:
  to             (필수) 수신자 이메일 주소 (쉼표 구분)
  topic          이메일 주제/의도 (AI가 내용 생성)  ← subject+body 없을 때 사용
  subject        직접 지정한 제목 (있으면 AI 생성 건너뜀)
  body           직접 지정한 본문 (있으면 AI 생성 건너뜀)
  from_name      발신자 표시 이름 (기본: "RPA System")
  attachments    첨부 파일 경로 (JSON 배열 또는 쉼표 구분)
  attach_all     "true"이면 output 디렉토리의 모든 파일 자동 첨부
  tone           톤 ("formal"/"friendly"/"casual", 기본: "formal")
  language       언어 ("ko"/"en", 기본: "ko")
  body_type      "text" | "html" (기본: "html")
  variable_name  결과를 저장할 변수명 (선택)

환경변수:
  SMTP_HOST / SMTP_PORT / SMTP_USER / SMTP_PASSWORD / SMTP_USE_TLS
"""

import os
import json
import glob
import smtplib
import mimetypes
import traceback
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders

from .base import BaseExecutor


class SmartEmailExecutor(BaseExecutor):

    # ── HTML 이메일 래퍼 ──
    HTML_WRAPPER = """<!DOCTYPE html>
<html><head><meta charset="utf-8"></head>
<body style="font-family:'맑은 고딕','Apple SD Gothic Neo',Arial,sans-serif;
             line-height:1.8; color:#333; max-width:640px; margin:0 auto;
             padding:24px;">
  <div style="border-bottom:3px solid #2563eb; padding-bottom:12px; margin-bottom:20px;">
    <h2 style="margin:0; color:#1e40af;">{subject}</h2>
  </div>
  <div style="font-size:14px;">
    {body}
  </div>
  <div style="margin-top:32px; padding-top:16px; border-top:1px solid #e5e7eb;
              font-size:11px; color:#9ca3af;">
    이 메일은 RPA 자동화 시스템에서 발송되었습니다.
  </div>
</body></html>"""

    async def execute(self, page, params, resolver):
        # ── 파라미터 해석 ──
        to_raw = resolver.resolve(params.get("to", ""))
        topic = resolver.resolve(params.get("topic", ""))
        subject = resolver.resolve(params.get("subject", ""))
        body = resolver.resolve(params.get("body", ""))
        from_name = resolver.resolve(params.get("from_name", "RPA System"))
        body_type = params.get("body_type", "html").lower()
        tone = params.get("tone", "formal").lower()
        language = params.get("language", "ko").lower()
        attach_all = str(params.get("attach_all", "false")).lower() in ("true", "1", "yes")
        attachments_raw = resolver.resolve(params.get("attachments", ""))
        variable_name = params.get("variable_name", "")

        # SMTP 설정
        smtp_host = resolver.resolve(params.get("smtp_host", "")) or os.getenv("SMTP_HOST", "smtp.gmail.com")
        smtp_port = int(resolver.resolve(params.get("smtp_port", "")) or os.getenv("SMTP_PORT", "587"))
        smtp_user = resolver.resolve(params.get("smtp_user", "")) or os.getenv("SMTP_USER", "")
        smtp_password = resolver.resolve(params.get("smtp_password", "")) or os.getenv("SMTP_PASSWORD", "")
        use_tls = str(
            resolver.resolve(params.get("smtp_use_tls", "")) or os.getenv("SMTP_USE_TLS", "true")
        ).lower() in ("true", "1", "yes")

        # ── 검증 ──
        if not to_raw:
            return {"status": "error", "message": "수신자(to)가 비어있습니다"}
        if not smtp_user:
            return {"status": "error", "message": "SMTP_USER 환경변수를 설정하세요"}
        if not smtp_password:
            return {"status": "error", "message": "SMTP_PASSWORD 환경변수를 설정하세요"}

        # 수신자 파싱
        if isinstance(to_raw, list):
            recipients = [r.strip() for r in to_raw if r.strip()]
        else:
            recipients = [addr.strip() for addr in str(to_raw).split(",") if addr.strip()]

        # ── AI 이메일 내용 생성 ──
        ai_generated = False
        if topic and (not subject or not body):
            print(f"[SmartEmail] AI 생성 시작: topic='{topic}', tone={tone}, lang={language}")
            try:
                gen = await self._generate_email_content(topic, tone, language, resolver)
                if not subject:
                    subject = gen.get("subject", topic)
                if not body:
                    body = gen.get("body", "")
                ai_generated = True
                print(f"[SmartEmail] AI 생성 완료: subject='{subject}', body={len(body)}자")
            except Exception as e:
                print(f"[SmartEmail] AI 생성 실패, 기본값 사용: {e}")
                if not subject:
                    subject = topic
                if not body:
                    body = f"<p>{topic}</p><p>자세한 내용은 첨부 파일을 확인해 주세요.</p>"

        if not subject:
            subject = "(No Subject)"
        if not body:
            body = "(No Content)"

        # ── 첨부 파일 수집 ──
        output_path = resolver.context.get("__output_path__", "")
        attachment_paths = self._collect_attachments(attachments_raw, attach_all, output_path, resolver)

        # ── HTML 래핑 ──
        if body_type == "html" and "<html" not in body.lower():
            # 줄바꿈을 <br>로 변환 (일반 텍스트가 넘어온 경우)
            if "<p>" not in body and "<div>" not in body:
                body = body.replace("\n", "<br>\n")
            final_body = self.HTML_WRAPPER.format(subject=subject, body=body)
        else:
            final_body = body

        # ── 이메일 구성 ──
        msg = MIMEMultipart()
        msg["From"] = f"{from_name} <{smtp_user}>"
        msg["To"] = ", ".join(recipients)
        msg["Subject"] = subject

        if body_type == "html":
            msg.attach(MIMEText(final_body, "html", "utf-8"))
        else:
            msg.attach(MIMEText(final_body, "plain", "utf-8"))

        # 파일 첨부
        attached_files = []
        for fpath in attachment_paths:
            if os.path.exists(fpath) and os.path.isfile(fpath):
                try:
                    self._attach_file(msg, fpath)
                    fname = os.path.basename(fpath)
                    fsize = os.path.getsize(fpath)
                    attached_files.append({"name": fname, "size": fsize})
                    print(f"[SmartEmail] 첨부: {fname} ({fsize:,} bytes)")
                except Exception as e:
                    print(f"[SmartEmail] 첨부 실패 ({fpath}): {e}")
            else:
                print(f"[SmartEmail] 첨부 파일 없음: {fpath}")

        # ── SMTP 전송 ──
        try:
            if use_tls:
                server = smtplib.SMTP(smtp_host, smtp_port, timeout=30)
                server.ehlo()
                server.starttls()
                server.ehlo()
            else:
                server = smtplib.SMTP(smtp_host, smtp_port, timeout=30)

            server.login(smtp_user, smtp_password)
            server.sendmail(smtp_user, recipients, msg.as_string())
            server.quit()

            result_msg = (
                f"이메일 전송 완료 → {', '.join(recipients)} "
                f"(제목: {subject}, 첨부: {len(attached_files)}개"
                f"{', AI생성' if ai_generated else ''})"
            )
            print(f"[SmartEmail] {result_msg}")

            result = {
                "status": "success",
                "recipients": recipients,
                "subject": subject,
                "body_length": len(body),
                "attachments": attached_files,
                "ai_generated": ai_generated,
                "message": result_msg,
            }

            if variable_name:
                resolver.context[variable_name] = result

            return result

        except smtplib.SMTPAuthenticationError as e:
            error_msg = f"SMTP 인증 실패: {e}. Gmail은 앱 비밀번호를 사용하세요."
            print(f"[SmartEmail] {error_msg}")
            raise Exception(error_msg)
        except Exception as e:
            error_msg = f"이메일 전송 실패: {e}"
            print(f"[SmartEmail] {error_msg}")
            traceback.print_exc()
            raise Exception(error_msg)

    # ──────────────────────────────────────────────
    #  AI 이메일 내용 생성
    # ──────────────────────────────────────────────

    async def _generate_email_content(
        self, topic: str, tone: str, language: str, resolver
    ) -> dict:
        """LLM을 사용해 이메일 제목+본문 생성."""
        from backend.app.agent.llm_client import get_llm_client

        client = get_llm_client()

        tone_desc = {
            "formal": "격식체, 비즈니스",
            "friendly": "친근하지만 정중한",
            "casual": "편한 말투",
        }.get(tone, "격식체, 비즈니스")

        lang_desc = "한국어" if language == "ko" else "English"

        # 컨텍스트에서 추가 정보 수집 (이전 노드 결과 등)
        context_info = ""
        ctx = resolver.context
        for key, val in ctx.items():
            if key.startswith("__"):
                continue
            if isinstance(val, (list, dict)):
                snippet = json.dumps(val, ensure_ascii=False)[:500]
                context_info += f"\n- {key}: {snippet}"
            elif isinstance(val, str) and len(val) > 0:
                context_info += f"\n- {key}: {val[:300]}"

        system_prompt = f"""당신은 전문적인 이메일 작성 어시스턴트입니다.
사용자의 요청에 따라 이메일 제목(subject)과 본문(body)을 생성합니다.

규칙:
- 언어: {lang_desc}
- 톤: {tone_desc}
- 본문은 HTML 태그(<p>, <ul>, <li>, <strong> 등)를 사용하세요.
- 간결하고 명확하게 작성하세요.
- 인사말과 마무리를 포함하세요.
- JSON 형식으로만 응답하세요: {{"subject": "...", "body": "..."}}"""

        user_content = f"다음 주제/의도로 이메일을 작성해 주세요:\n\n{topic}"
        if context_info:
            user_content += f"\n\n참고할 수 있는 데이터:{context_info}"

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]

        result = await client.chat(messages, temperature=0.7)
        content = result.get("content", "")

        # JSON 파싱
        try:
            # 코드 블록 제거
            cleaned = content.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[-1]
                if cleaned.endswith("```"):
                    cleaned = cleaned[:-3].strip()
                elif "```" in cleaned:
                    cleaned = cleaned[:cleaned.rfind("```")].strip()

            parsed = json.loads(cleaned)
            return {
                "subject": parsed.get("subject", topic),
                "body": parsed.get("body", f"<p>{topic}</p>"),
            }
        except (json.JSONDecodeError, ValueError):
            # JSON 파싱 실패 시 텍스트 자체를 body로 사용
            print(f"[SmartEmail] LLM 응답 JSON 파싱 실패, 텍스트 직접 사용")
            return {
                "subject": topic,
                "body": f"<p>{content}</p>",
            }

    # ──────────────────────────────────────────────
    #  첨부 파일 수집
    # ──────────────────────────────────────────────

    def _collect_attachments(
        self, attachments_raw, attach_all: bool, output_path: str, resolver
    ) -> list:
        """첨부 파일 경로 목록 수집."""
        paths = []

        # 1) 직접 지정된 첨부 파일
        if attachments_raw:
            if isinstance(attachments_raw, list):
                paths.extend(attachments_raw)
            elif isinstance(attachments_raw, str):
                try:
                    parsed = json.loads(attachments_raw)
                    if isinstance(parsed, list):
                        paths.extend(parsed)
                    else:
                        paths.append(str(parsed))
                except (json.JSONDecodeError, ValueError):
                    paths.extend([p.strip() for p in attachments_raw.split(",") if p.strip()])

        # 2) attach_all: output 디렉토리의 모든 파일
        if attach_all and output_path and os.path.isdir(output_path):
            for f in os.listdir(output_path):
                fpath = os.path.join(output_path, f)
                if os.path.isfile(fpath) and fpath not in paths:
                    paths.append(fpath)

        # 3) 에이전트 업로드 파일 자동 첨부 (__attached_file_N 변수)
        ctx = resolver.context
        for key, val in ctx.items():
            if key.startswith("__attached_file_") and isinstance(val, str) and os.path.isfile(val) and val not in paths:
                paths.append(val)
                print(f"[SmartEmail] 에이전트 업로드 파일 자동 첨부: {os.path.basename(val)}")

        # 4) 변수에 저장된 파일 경로 자동 감지
        for key, val in ctx.items():
            if key.startswith("__"):
                continue
            if isinstance(val, str) and os.path.isfile(val) and val not in paths:
                if attach_all:
                    paths.append(val)

        # 상대 경로 → 절대 경로 변환
        resolved = []
        for p in paths:
            if not os.path.isabs(p) and output_path:
                full = os.path.join(output_path, os.path.basename(p))
                resolved.append(full)
            else:
                resolved.append(p)

        return resolved

    # ──────────────────────────────────────────────
    #  파일 첨부
    # ──────────────────────────────────────────────

    def _attach_file(self, msg, file_path: str):
        """파일을 이메일에 첨부."""
        filename = os.path.basename(file_path)
        content_type, _ = mimetypes.guess_type(file_path)
        if content_type is None:
            content_type = "application/octet-stream"

        maintype, subtype = content_type.split("/", 1)

        with open(file_path, "rb") as f:
            part = MIMEBase(maintype, subtype)
            part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", "attachment", filename=filename)
            msg.attach(part)
