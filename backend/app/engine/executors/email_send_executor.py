"""
이메일 전송 실행기

기능:
  - SMTP를 통한 이메일 전송
  - HTML 본문 지원
  - 파일 첨부 지원 (output 디렉토리 내 파일)
  - 환경변수 기반 SMTP 설정

환경변수:
  SMTP_HOST     — SMTP 서버 주소 (기본: smtp.gmail.com)
  SMTP_PORT     — SMTP 포트 (기본: 587)
  SMTP_USER     — SMTP 로그인 계정
  SMTP_PASSWORD  — SMTP 비밀번호 (Gmail의 경우 앱 비밀번호)
  SMTP_USE_TLS  — TLS 사용 여부 (기본: true)

params:
  to           (필수) 수신자 이메일 주소 (쉼표 구분으로 여러 명)
  subject      (필수) 제목
  body         (필수) 본문 (HTML 지원)
  from_name    발신자 표시 이름 (기본: "RPA System")
  attachments  첨부 파일 경로 목록 (JSON 배열 또는 쉼표 구분 문자열)
  body_type    "text" | "html" (기본: "html")
"""

import os
import json
import smtplib
import mimetypes
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from .base import BaseExecutor


class EmailSendExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        # 파라미터 해석
        to_raw = resolver.resolve(params.get("to", ""))
        subject = resolver.resolve(params.get("subject", "(No Subject)"))
        body = resolver.resolve(params.get("body", ""))
        from_name = resolver.resolve(params.get("from_name", "RPA System"))
        body_type = params.get("body_type", "html").lower()
        attachments_raw = resolver.resolve(params.get("attachments", ""))

        # SMTP 설정 (환경변수 또는 params에서)
        smtp_host = resolver.resolve(params.get("smtp_host", "")) or os.getenv("SMTP_HOST", "smtp.gmail.com")
        smtp_port = int(resolver.resolve(params.get("smtp_port", "")) or os.getenv("SMTP_PORT", "587"))
        smtp_user = resolver.resolve(params.get("smtp_user", "")) or os.getenv("SMTP_USER", "")
        smtp_password = resolver.resolve(params.get("smtp_password", "")) or os.getenv("SMTP_PASSWORD", "")
        use_tls = str(
            resolver.resolve(params.get("smtp_use_tls", "")) or os.getenv("SMTP_USE_TLS", "true")
        ).lower() in ("true", "1", "yes")

        if not to_raw:
            return {"status": "error", "message": "수신자(to)가 비어있습니다"}
        if not smtp_user:
            return {"status": "error", "message": "SMTP_USER가 설정되지 않았습니다 (환경변수 또는 params)"}
        if not smtp_password:
            return {"status": "error", "message": "SMTP_PASSWORD가 설정되지 않았습니다"}

        # 수신자 파싱
        if isinstance(to_raw, list):
            recipients = to_raw
        else:
            recipients = [addr.strip() for addr in to_raw.split(",") if addr.strip()]

        # 첨부 파일 파싱
        attachment_paths = self._parse_attachments(attachments_raw, resolver)

        # 이메일 구성
        msg = MIMEMultipart()
        msg["From"] = f"{from_name} <{smtp_user}>"
        msg["To"] = ", ".join(recipients)
        msg["Subject"] = subject

        # 본문 추가
        if body_type == "html":
            msg.attach(MIMEText(body, "html", "utf-8"))
        else:
            msg.attach(MIMEText(body, "plain", "utf-8"))

        # 첨부 파일 추가
        attached_files = []
        for file_path in attachment_paths:
            if os.path.exists(file_path):
                try:
                    self._attach_file(msg, file_path)
                    attached_files.append(os.path.basename(file_path))
                    print(f"[EmailSend] 첨부: {file_path}")
                except Exception as e:
                    print(f"[EmailSend] 첨부 실패 ({file_path}): {e}")
            else:
                print(f"[EmailSend] 첨부 파일 없음: {file_path}")

        # 전송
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
                f"이메일 전송 완료: {', '.join(recipients)} "
                f"(제목: {subject}, 첨부: {len(attached_files)}개)"
            )
            print(f"[EmailSend] {result_msg}")

            return {
                "status": "success",
                "recipients": recipients,
                "subject": subject,
                "attachments": attached_files,
                "message": result_msg,
            }

        except smtplib.SMTPAuthenticationError as e:
            error_msg = f"SMTP 인증 실패: {e}. Gmail의 경우 앱 비밀번호를 사용하세요."
            print(f"[EmailSend] {error_msg}")
            raise Exception(error_msg)

        except Exception as e:
            error_msg = f"이메일 전송 실패: {e}"
            print(f"[EmailSend] {error_msg}")
            raise Exception(error_msg)

    def _parse_attachments(self, raw, resolver) -> list:
        """첨부 파일 경로 목록 파싱."""
        if not raw:
            return []

        output_path = resolver.context.get("__output_path__", "")

        if isinstance(raw, list):
            paths = raw
        elif isinstance(raw, str):
            try:
                paths = json.loads(raw)
            except (json.JSONDecodeError, ValueError):
                paths = [p.strip() for p in raw.split(",") if p.strip()]
        else:
            return []

        # 상대 경로를 output_path 기준으로 변환
        resolved_paths = []
        for p in paths:
            if not os.path.isabs(p) and output_path:
                resolved_paths.append(os.path.join(output_path, p))
            else:
                resolved_paths.append(p)

        return resolved_paths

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
