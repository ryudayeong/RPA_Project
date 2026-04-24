"""
AI 스마트 이메일 파이프라인 테스트
=================================

테스트 항목:
  1) AI 이메일 내용 생성 (Groq LLM)
  2) 파일 첨부 수집 로직
  3) 뉴스 수집 → 엑셀 저장 → AI 메일 발송 (Full-Loop)
  4) 반복 발송 테스트 (3회)

사용법:
  python scripts/test_smart_email.py
"""

import os
import sys
import json
import asyncio
import uuid
from datetime import datetime
from pathlib import Path

# 프로젝트 루트
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from dotenv import load_dotenv
load_dotenv()

# ── 결과 출력 헬퍼 ──

def header(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")

def result(ok: bool, msg: str):
    status = "PASS" if ok else "FAIL"
    icon = "[+]" if ok else "[-]"
    print(f"  {icon} {status}: {msg}")
    return ok

# ══════════════════════════════════════════════
#  Test 1: AI 이메일 내용 생성
# ══════════════════════════════════════════════

async def test_1_ai_generation():
    header("Test 1: AI 이메일 내용 생성 (Groq LLM)")

    try:
        from backend.app.agent.llm_client import get_llm_client
        client = get_llm_client()
        print(f"  LLM Client: {client.__class__.__name__}")

        messages = [
            {
                "role": "system",
                "content": (
                    "당신은 전문적인 이메일 작성 어시스턴트입니다. "
                    "JSON 형식으로만 응답하세요: {\"subject\": \"...\", \"body\": \"...\"} "
                    "본문은 HTML 태그를 사용하세요. 한국어로 작성하세요."
                ),
            },
            {
                "role": "user",
                "content": "RPA 시스템으로 수집한 인공지능 뉴스 10건의 리포트를 보내는 메일을 작성해주세요.",
            },
        ]

        resp = await client.chat(messages, temperature=0.7)
        content = resp.get("content", "")
        print(f"  LLM 응답 길이: {len(content)}자")
        print(f"  LLM 모델: {resp.get('model', 'unknown')}")

        # JSON 파싱 시도
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1]
            if "```" in cleaned:
                cleaned = cleaned[:cleaned.rfind("```")].strip()

        parsed = json.loads(cleaned)
        subject = parsed.get("subject", "")
        body = parsed.get("body", "")

        print(f"\n  --- 생성된 이메일 ---")
        print(f"  제목: {subject}")
        print(f"  본문 미리보기: {body[:200]}...")
        print(f"  --- 끝 ---\n")

        ok = bool(subject and body and len(body) > 50)
        return result(ok, f"AI 이메일 생성 {'성공' if ok else '실패'} (제목: {len(subject)}자, 본문: {len(body)}자)")

    except Exception as e:
        return result(False, f"AI 이메일 생성 오류: {e}")


# ══════════════════════════════════════════════
#  Test 2: 첨부 파일 수집 로직
# ══════════════════════════════════════════════

async def test_2_attachment_collection():
    header("Test 2: 파일 첨부 수집 로직")

    try:
        from backend.app.engine.executors.smart_email_executor import SmartEmailExecutor
        from backend.app.engine.resolver import VariableResolver

        executor = SmartEmailExecutor()

        # 테스트용 output 디렉토리
        test_output = ROOT / "test_pipeline_output" / "email_test"
        test_output.mkdir(parents=True, exist_ok=True)

        # 테스트 파일 생성
        (test_output / "report.xlsx").write_bytes(b"fake excel content")
        (test_output / "screenshot.png").write_bytes(b"fake png content")
        (test_output / "data.json").write_text('{"test": true}', encoding="utf-8")

        ctx = {"__output_path__": str(test_output)}
        resolver = VariableResolver(ctx)

        # Case A: 쉼표 구분 문자열
        paths_a = executor._collect_attachments("report.xlsx, screenshot.png", False, str(test_output), resolver)
        ok_a = result(len(paths_a) == 2, f"쉼표 구분 파싱: {len(paths_a)}개 파일")

        # Case B: attach_all
        paths_b = executor._collect_attachments("", True, str(test_output), resolver)
        ok_b = result(len(paths_b) >= 3, f"attach_all: {len(paths_b)}개 파일")

        # Case C: JSON 배열
        paths_c = executor._collect_attachments('["report.xlsx"]', False, str(test_output), resolver)
        ok_c = result(len(paths_c) == 1, f"JSON 배열: {len(paths_c)}개 파일")

        return ok_a and ok_b and ok_c

    except Exception as e:
        return result(False, f"첨부 수집 오류: {e}")


# ══════════════════════════════════════════════
#  Test 3: SmartEmailExecutor 통합 (뉴스 수집 → AI 메일)
# ══════════════════════════════════════════════

async def test_3_full_pipeline(recipient: str, round_num: int):
    header(f"Test 3-{round_num}: Full Pipeline (뉴스 수집 → AI 메일) → {recipient}")

    from database import SessionLocal, Execution, Workflow, Project
    from backend.app.engine.workflow_engine import WorkflowEngine

    db = SessionLocal()
    try:
        # DB에서 첫 번째 프로젝트 가져오기
        project = db.query(Project).first()
        if not project:
            return result(False, "프로젝트가 없습니다. DB를 확인하세요.")

        # 테스트 워크플로우 definition
        keyword = "인공지능"
        definition = {
            "nodes": [
                {"id": "node_1", "type": "url_navigate", "data": {"type": "url_navigate", "label": "네이버 뉴스 검색", "params": {"url": f"https://search.naver.com/search.naver?where=news&query={keyword}"}}},
                {"id": "node_2", "type": "wait", "data": {"type": "wait", "label": "페이지 로드 대기", "params": {"ms": "5000"}}},
                {"id": "node_3", "type": "js_execute", "data": {"type": "js_execute", "label": "뉴스 추출", "params": {
                    "script": "(() => { const links = document.querySelectorAll('a[href]'); const seen = new Set(); const articles = []; for (const a of links) { const href = a.href || ''; const text = a.textContent.trim(); if (text.length < 10 || text.length > 200) continue; if (seen.has(href)) continue; if (/static|promotion|channelPromo/.test(href)) continue; if (!/article|newsView|articleView/.test(href)) continue; const p = a.parentElement ? a.parentElement.textContent.trim() : ''; if (p.length > text.length * 3) continue; seen.add(href); articles.push({ title: text, link: href }); } return JSON.stringify(articles.slice(0, 10)); })()",
                    "variable_name": "news_articles",
                }}},
                {"id": "node_4", "type": "screenshot", "data": {"type": "screenshot", "label": "뉴스 스크린샷", "params": {"fileName": "news_screenshot.png"}}},
                {"id": "node_5", "type": "excel_write", "data": {"type": "excel_write", "label": "뉴스 엑셀 저장", "params": {
                    "filePath": "news_report.xlsx",
                    "data": "{{news_articles}}",
                    "sheet": "뉴스목록",
                    "title": f"{keyword} 뉴스 리포트",
                }}},
                {"id": "node_6", "type": "smart_email_send", "data": {"type": "smart_email_send", "label": "AI 메일 발송", "params": {
                    "to": recipient,
                    "topic": f"'{keyword}' 관련 최신 뉴스를 수집했습니다. 주요 기사와 함께 첨부된 엑셀 파일과 스크린샷을 확인해 주세요. (테스트 {round_num}/3)",
                    "attachments": "news_report.xlsx, news_screenshot.png",
                    "tone": "formal",
                    "language": "ko",
                }}},
            ],
            "edges": [
                {"id": "e1", "source": "node_1", "target": "node_2"},
                {"id": "e2", "source": "node_2", "target": "node_3"},
                {"id": "e3", "source": "node_3", "target": "node_4"},
                {"id": "e4", "source": "node_4", "target": "node_5"},
                {"id": "e5", "source": "node_5", "target": "node_6"},
            ],
        }

        # 임시 워크플로우 + Execution 생성
        wf = Workflow(
            id=str(uuid.uuid4()),
            project_id=project.id,
            user_id=project.user_id,
            name=f"[테스트] AI 스마트 메일 #{round_num}",
            definition=definition,
        )
        db.add(wf)
        db.flush()

        exec_record = Execution(
            id=str(uuid.uuid4()),
            workflow_id=wf.id,
            user_id=project.user_id,
            status="running",
            started_at=datetime.utcnow(),
        )
        db.add(exec_record)
        db.commit()

        print(f"  Execution ID: {exec_record.id}")
        print(f"  Workflow: {wf.name}")
        print(f"  Recipient: {recipient}")

        # 엔진 실행
        engine = WorkflowEngine(exec_record.id, definition)
        final_result = await engine.execute()

        status = final_result.get("status", "unknown")
        nodes_ok = final_result.get("completed_nodes", 0)
        total = final_result.get("total_nodes", 0)

        print(f"\n  실행 결과: {status}")
        print(f"  완료 노드: {nodes_ok}/{total}")

        # 출력 파일 확인
        output_dir = os.path.join("output", exec_record.id)
        if os.path.isdir(output_dir):
            files = os.listdir(output_dir)
            print(f"  출력 파일: {files}")
            for f in files:
                fp = os.path.join(output_dir, f)
                print(f"    - {f}: {os.path.getsize(fp):,} bytes")

        ok = status == "success" and nodes_ok == total
        return result(ok, f"Round {round_num}: {status} ({nodes_ok}/{total} nodes)")

    except Exception as e:
        import traceback
        traceback.print_exc()
        return result(False, f"Round {round_num} 오류: {e}")
    finally:
        db.close()


# ══════════════════════════════════════════════
#  메인
# ══════════════════════════════════════════════

async def main():
    print("\n" + "=" * 60)
    print("  AI 스마트 이메일 파이프라인 테스트")
    print(f"  시작: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    results = []

    # SMTP 설정 확인
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_pass = os.getenv("SMTP_PASSWORD", "")
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    recipient = "curie01@yu.ac.kr"

    print(f"\n  SMTP Host: {smtp_host}")
    print(f"  SMTP User: {smtp_user or '(미설정)'}")
    print(f"  SMTP Pass: {'***' + smtp_pass[-4:] if len(smtp_pass) > 4 else '(미설정)'}")
    print(f"  수신자: {recipient}")

    # Test 1: AI 생성
    results.append(await test_1_ai_generation())

    # Test 2: 첨부 수집
    results.append(await test_2_attachment_collection())

    # Test 3: Full Pipeline (SMTP 설정이 있을 때만)
    if smtp_user and smtp_pass:
        for round_num in range(1, 4):
            print(f"\n  >>> Round {round_num}/3 시작...")
            results.append(await test_3_full_pipeline(recipient, round_num))
            if round_num < 3:
                print(f"  (다음 라운드 대기 5초...)")
                await asyncio.sleep(5)
    else:
        print("\n  [!] SMTP_USER / SMTP_PASSWORD 미설정 → Full Pipeline 건너뜀")
        print("      .env 파일에 SMTP 설정 후 다시 실행하세요.")

    # ── 최종 리포트 ──
    header("테스트 결과 요약")
    passed = sum(1 for r in results if r)
    total = len(results)

    for i, r in enumerate(results):
        print(f"  Test {i+1}: {'PASS' if r else 'FAIL'}")

    print(f"\n  총 {total}개 테스트 중 {passed}개 통과")
    print(f"  완료: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    if passed == total:
        print("\n  ALL TESTS PASSED!")
    else:
        print(f"\n  {total - passed}개 테스트 실패")


if __name__ == "__main__":
    asyncio.run(main())
