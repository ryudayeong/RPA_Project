"""Quick SMTP connection + send test"""
import os, sys, smtplib
from pathlib import Path
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
from dotenv import load_dotenv
load_dotenv()

host = os.getenv("SMTP_HOST", "smtp.naver.com")
port = int(os.getenv("SMTP_PORT", "587"))
user = os.getenv("SMTP_USER", "")
pw   = os.getenv("SMTP_PASSWORD", "")
recipient = "curie01@yu.ac.kr"

print(f"SMTP: {host}:{port}")
print(f"User: {user}")
print(f"Pass: {'*' * (len(pw)-2) + pw[-2:] if pw else '(empty)'}")
print(f"To:   {recipient}")
print()

try:
    print("[1] Connecting...")
    server = smtplib.SMTP(host, port, timeout=15)
    server.ehlo()
    print("[2] STARTTLS...")
    server.starttls()
    server.ehlo()
    print("[3] Login...")
    server.login(user, pw)
    print("[4] Login OK!")

    # Test email
    msg = MIMEMultipart()
    msg["From"] = f"RPA System <{user}>"
    msg["To"] = recipient
    msg["Subject"] = "[RPA Test] SMTP 연결 테스트"

    body = """<html><body>
<h2 style="color:#2563eb;">RPA SMTP 연결 테스트 성공</h2>
<p>이 메일은 RPA 자동화 시스템의 SMTP 연결 테스트 메일입니다.</p>
<p><strong>발신:</strong> {user}</p>
<p><strong>수신:</strong> {recipient}</p>
<hr style="border-top:1px solid #e5e7eb;">
<p style="font-size:11px;color:#9ca3af;">RPA Automation System</p>
</body></html>""".format(user=user, recipient=recipient)

    msg.attach(MIMEText(body, "html", "utf-8"))

    # Attach a small test file
    test_file = ROOT / "test_pipeline_output" / "email_test" / "report.xlsx"
    if test_file.exists():
        with open(test_file, "rb") as f:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", "attachment", filename="test_report.xlsx")
            msg.attach(part)
        print(f"[5] Attached: {test_file.name} ({test_file.stat().st_size} bytes)")

    print("[6] Sending...")
    server.sendmail(user, [recipient], msg.as_string())
    server.quit()
    print("\n=== SUCCESS: Email sent! ===")

except Exception as e:
    print(f"\n=== FAILED: {e} ===")
    import traceback
    traceback.print_exc()
