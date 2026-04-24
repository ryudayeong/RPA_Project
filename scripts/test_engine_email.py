"""
워크플로우 엔진을 통한 네이버 메일 발송 테스트
================================================

AI Agent가 생성하는 것과 동일한 워크플로우 definition을
WorkflowEngine으로 실행하여 실제 메일 발송을 검증한다.
"""

import os
import sys
import uuid
import asyncio
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from dotenv import load_dotenv
load_dotenv()


NAVER_ID = "7wngud"
NAVER_PW = "gudwnrla123!"
RECIPIENT = "curie01@yu.ac.kr"


async def test_engine_email():
    """WorkflowEngine을 사용한 네이버 메일 발송 테스트"""
    from database import SessionLocal, Execution, Workflow, Project
    from backend.app.engine.workflow_engine import WorkflowEngine

    now_str = datetime.now().strftime('%H:%M:%S')
    subject = f"[RPA 엔진 테스트] AI 자동화 메일 - {now_str}"
    body_text = (
        f"안녕하세요.\n\n"
        f"이 메일은 RPA WorkflowEngine을 통한 자동화 메일 발송 테스트입니다.\n\n"
        f"발송 시각: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"발송 방식: WorkflowEngine + Playwright (headless=False)\n\n"
        f"감사합니다.\nRPA System"
    )

    # AI Agent가 생성하는 것과 동일한 워크플로우 definition
    definition = {
        "nodes": [
            {"id": "n0", "type": "manual_trigger", "position": {"x": 250, "y": 0}, "data": {"label": "시작"}},
            {"id": "n1", "type": "url_navigate", "position": {"x": 250, "y": 120}, "data": {"label": "네이버 로그인", "params": {"url": "https://nid.naver.com/nidlogin.login"}}},
            {"id": "n2", "type": "wait", "position": {"x": 250, "y": 240}, "data": {"label": "로그인 페이지 대기", "params": {"selector": "#id", "timeout": "10000"}}},
            {"id": "n3", "type": "text_input", "position": {"x": 250, "y": 360}, "data": {"label": "아이디 입력", "params": {"selector": "#id", "value": NAVER_ID}}},
            {"id": "n4", "type": "text_input", "position": {"x": 250, "y": 480}, "data": {"label": "비밀번호 입력", "params": {"selector": "#pw", "value": NAVER_PW}}},
            {"id": "n5", "type": "click", "position": {"x": 250, "y": 600}, "data": {"label": "로그인 버튼", "params": {"selector": ".btn_login"}}},
            {"id": "n6", "type": "wait", "position": {"x": 250, "y": 720}, "data": {"label": "로그인 완료 대기", "params": {"ms": "5000"}}},
            {"id": "n7", "type": "url_navigate", "position": {"x": 250, "y": 840}, "data": {"label": "메일 작성 페이지", "params": {"url": "https://mail.naver.com/write"}}},
            {"id": "n8", "type": "wait", "position": {"x": 250, "y": 960}, "data": {"label": "메일 페이지 대기", "params": {"selector": "#recipient_input_element", "timeout": "15000"}}},
            {"id": "n9", "type": "click", "position": {"x": 250, "y": 1080}, "data": {"label": "받는사람 필드 클릭", "params": {"selector": "#recipient_input_element"}}},
            {"id": "n10", "type": "keyboard", "position": {"x": 250, "y": 1200}, "data": {"label": "받는사람 입력", "params": {"text": RECIPIENT}}},
            {"id": "n11", "type": "keyboard", "position": {"x": 250, "y": 1320}, "data": {"label": "받는사람 확정", "params": {"key": "Enter"}}},
            {"id": "n12", "type": "keyboard", "position": {"x": 250, "y": 1440}, "data": {"label": "드롭다운 닫기", "params": {"key": "Escape"}}},
            {"id": "n13", "type": "wait", "position": {"x": 250, "y": 1560}, "data": {"label": "입력 대기", "params": {"ms": "500"}}},
            {"id": "n14", "type": "click", "position": {"x": 250, "y": 1680}, "data": {"label": "제목 필드 클릭", "params": {"selector": "#subject_title"}}},
            {"id": "n15", "type": "keyboard", "position": {"x": 250, "y": 1800}, "data": {"label": "제목 입력", "params": {"text": subject}}},
            {"id": "n16", "type": "wait", "position": {"x": 250, "y": 1920}, "data": {"label": "제목 입력 대기", "params": {"ms": "500"}}},
            {"id": "n17", "type": "iframe", "position": {"x": 250, "y": 2040}, "data": {"label": "본문 iframe 진입", "params": {"selector": ".editor_area iframe", "action": "enter"}}},
            {"id": "n18", "type": "click", "position": {"x": 250, "y": 2160}, "data": {"label": "본문 영역 클릭", "params": {"selector": "body"}}},
            {"id": "n19", "type": "keyboard", "position": {"x": 250, "y": 2280}, "data": {"label": "본문 입력", "params": {"text": body_text}}},
            {"id": "n20", "type": "iframe", "position": {"x": 250, "y": 2400}, "data": {"label": "본문 iframe 나가기", "params": {"action": "exit"}}},
            {"id": "n21", "type": "wait", "position": {"x": 250, "y": 2520}, "data": {"label": "전송 준비 대기", "params": {"ms": "1000"}}},
            {"id": "n22", "type": "screenshot", "position": {"x": 250, "y": 2640}, "data": {"label": "발송 전 스크린샷", "params": {"fileName": "before_send.png"}}},
            {"id": "n23", "type": "click", "position": {"x": 250, "y": 2760}, "data": {"label": "보내기 버튼 클릭", "params": {"selector": "button.button_write_task"}}},
            {"id": "n24", "type": "wait", "position": {"x": 250, "y": 2880}, "data": {"label": "전송 완료 대기", "params": {"ms": "3000"}}},
            {"id": "n25", "type": "screenshot", "position": {"x": 250, "y": 3000}, "data": {"label": "발송 후 스크린샷", "params": {"fileName": "after_send.png"}}},
        ],
        "edges": [
            {"id": f"e{i}", "source": f"n{i}", "target": f"n{i+1}"}
            for i in range(25)
        ],
    }

    print(f"\n{'='*60}")
    print(f"  WorkflowEngine 메일 발송 테스트")
    print(f"  발신: {NAVER_ID}@naver.com → 수신: {RECIPIENT}")
    print(f"  시작: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")

    db = SessionLocal()
    try:
        project = db.query(Project).first()
        if not project:
            print("  [-] 프로젝트가 없습니다")
            return False

        wf = Workflow(
            id=str(uuid.uuid4()),
            project_id=project.id,
            name="[엔진 메일 테스트]",
            definition=definition,
        )
        db.add(wf)
        db.flush()

        exec_id = str(uuid.uuid4())
        output_path = os.path.join(os.getcwd(), "output", exec_id)
        os.makedirs(output_path, exist_ok=True)

        exec_record = Execution(
            id=exec_id,
            workflow_id=wf.id,
            executed_by=project.owner_id,
            status="running",
            started_at=datetime.utcnow(),
            output_path=output_path,
        )
        db.add(exec_record)
        db.commit()

        print(f"  Execution ID: {exec_record.id}")

        # 엔진 실행
        engine = WorkflowEngine(exec_record.id, definition)
        await engine.execute()

        # DB에서 최종 상태 조회
        db.expire_all()
        exec_record = db.query(Execution).filter(Execution.id == exec_record.id).first()
        status = exec_record.status if exec_record else "unknown"
        progress = exec_record.progress or {} if exec_record else {}
        nodes_ok = progress.get("completed_nodes", 0)
        total = progress.get("total_nodes", 0)
        error_msg = exec_record.error_message if exec_record else ""

        print(f"\n  결과: {status}")
        print(f"  완료: {nodes_ok}/{total} nodes")
        if error_msg:
            print(f"  오류: {error_msg[:200]}")

        # 출력 파일 목록
        if os.path.isdir(output_path):
            files = os.listdir(output_path)
            if files:
                print(f"\n  출력 파일:")
                for f in files:
                    fp = os.path.join(output_path, f)
                    print(f"    - {f}: {os.path.getsize(fp):,} bytes")

        ok = status == "success"
        print(f"\n  {'[+] PASS' if ok else '[-] FAIL'}")
        print(f"  완료: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        return ok

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"  [-] FAIL: {e}")
        return False
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(test_engine_email())
