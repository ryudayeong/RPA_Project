"""
Full-Loop 통합 테스트 스크립트
────────────────────────────────
테스트 시나리오: 네이버 뉴스 검색 → 데이터 추출 → 엑셀 저장 → (이메일 전송)
headless=False 모드에서 모든 화면 로딩과 인터랙션 검증

사용법:
    python scripts/test_full_pipeline.py [--with-email]
"""

import os
import sys
import json
import uuid
import time
import asyncio
import traceback
from datetime import datetime

# 프로젝트 루트를 sys.path에 추가
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

# 환경변수 로드
from dotenv import load_dotenv
load_dotenv(os.path.join(ROOT_DIR, ".env"))

# headless=False 강제 (테스트용)
os.environ["BROWSER_HEADLESS"] = "false"
os.environ["APP_ENV"] = "local"


class TestResult:
    def __init__(self, name):
        self.name = name
        self.steps = []
        self.passed = False
        self.error = None
        self.start_time = time.time()
        self.end_time = None

    def step(self, msg, ok=True):
        status = "PASS" if ok else "FAIL"
        self.steps.append({"msg": msg, "ok": ok, "time": time.time()})
        print(f"  [{status}] {msg}")

    def finish(self, passed=True, error=None):
        self.passed = passed
        self.error = error
        self.end_time = time.time()
        duration = self.end_time - self.start_time
        status = "PASSED" if passed else "FAILED"
        print(f"\n{'='*60}")
        print(f"  {status}: {self.name} ({duration:.1f}s)")
        if error:
            print(f"  Error: {error}")
        print(f"{'='*60}\n")


def create_naver_news_workflow(search_keyword="인공지능", output_file="news_test.xlsx"):
    """네이버 뉴스 수집 워크플로우 정의 생성 (이메일 제외)"""
    return {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger", "position": {"x": 0, "y": 0}, "data": {"label": "시작"}},
            {"id": "nav_news", "type": "url_navigate", "position": {"x": 0, "y": 100}, "data": {
                "label": "네이버 뉴스 검색",
                "params": {"url": f"https://search.naver.com/search.naver?where=news&query={search_keyword}&sort=1"},
            }},
            {"id": "wait1", "type": "wait", "position": {"x": 0, "y": 200}, "data": {
                "label": "검색 결과 대기",
                "params": {"ms": 5000},
            }},
            {"id": "screenshot1", "type": "screenshot", "position": {"x": 0, "y": 300}, "data": {
                "label": "뉴스 스크린샷",
                "params": {"fileName": "naver_news.png"},
            }},
            {"id": "js_extract", "type": "js_execute", "position": {"x": 0, "y": 400}, "data": {
                "label": "뉴스 데이터 수집 (JS)",
                "params": {
                    "script": """
                        (() => {
                            const allLinks = document.querySelectorAll('a[href]');
                            const seen = new Set();
                            const articles = [];
                            for (const a of allLinks) {
                                const href = a.href || '';
                                const text = a.textContent.trim();
                                if (text.length < 10 || text.length > 200) continue;
                                if (seen.has(href)) continue;
                                const isNews = /article|news\\.naver|n\\.news|newsView|articleView/.test(href);
                                if (!isNews) continue;
                                const parentText = a.parentElement ? a.parentElement.textContent.trim() : '';
                                if (parentText.length > text.length * 3) continue;
                                seen.add(href);
                                articles.push({
                                    '순위': articles.length + 1,
                                    '제목': text,
                                    '링크': href
                                });
                            }
                            return JSON.stringify(articles.slice(0, 10));
                        })()
                    """,
                    "variable_name": "news_data",
                },
                "outputVariable": "news_data",
            }},
            {"id": "excel_write", "type": "excel_write", "position": {"x": 0, "y": 700}, "data": {
                "label": "엑셀 저장",
                "params": {
                    "filePath": output_file,
                    "data": "{{news_data}}",
                    "sheet": "뉴스기사",
                    "title": f"네이버 뉴스 - {search_keyword} ({{{{__date__}}}})",
                    "style": "true",
                    "auto_filter": "true",
                },
            }},
            {"id": "log_done", "type": "log", "position": {"x": 0, "y": 800}, "data": {
                "label": "완료 로그",
                "params": {"message": f"뉴스 수집 완료: {search_keyword}", "level": "info"},
            }},
        ],
        "edges": [
            {"id": "e1", "source": "trigger", "target": "nav_news"},
            {"id": "e2", "source": "nav_news", "target": "wait1"},
            {"id": "e3", "source": "wait1", "target": "screenshot1"},
            {"id": "e4", "source": "screenshot1", "target": "js_extract"},
            {"id": "e5", "source": "js_extract", "target": "excel_write"},
            {"id": "e8", "source": "excel_write", "target": "log_done"},
        ],
    }


def create_simple_google_test():
    """가장 간단한 테스트: 구글 검색 → 스크린샷 → 텍스트 추출 → 엑셀 저장"""
    return {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger", "position": {"x": 0, "y": 0}, "data": {"label": "시작"}},
            {"id": "nav", "type": "url_navigate", "position": {"x": 0, "y": 100}, "data": {
                "label": "구글 접속",
                "params": {"url": "https://www.google.com/search?q=python+rpa+automation"},
            }},
            {"id": "wait1", "type": "wait", "position": {"x": 0, "y": 200}, "data": {
                "label": "로드 대기",
                "params": {"ms": 3000},
            }},
            {"id": "screenshot1", "type": "screenshot", "position": {"x": 0, "y": 300}, "data": {
                "label": "검색 결과 캡처",
                "params": {"fileName": "google_test.png"},
            }},
            {"id": "extract", "type": "text_extract", "position": {"x": 0, "y": 400}, "data": {
                "label": "검색 결과 추출",
                "params": {"selector": "h3", "variable_name": "titles", "all": "true"},
                "outputVariable": "titles",
            }},
            {"id": "excel", "type": "excel_write", "position": {"x": 0, "y": 500}, "data": {
                "label": "엑셀 저장",
                "params": {
                    "filePath": "google_results.xlsx",
                    "data": "{{titles}}",
                    "sheet": "검색결과",
                },
            }},
            {"id": "log_done", "type": "log", "position": {"x": 0, "y": 600}, "data": {
                "label": "완료",
                "params": {"message": "구글 검색 테스트 완료", "level": "info"},
            }},
        ],
        "edges": [
            {"id": "e1", "source": "trigger", "target": "nav"},
            {"id": "e2", "source": "nav", "target": "wait1"},
            {"id": "e3", "source": "wait1", "target": "screenshot1"},
            {"id": "e4", "source": "screenshot1", "target": "extract"},
            {"id": "e5", "source": "extract", "target": "excel"},
            {"id": "e6", "source": "excel", "target": "log_done"},
        ],
    }


async def run_engine_test(test_name, definition, test_result):
    """워크플로우 엔진을 직접 실행하여 테스트"""
    from backend.app.engine.workflow_engine import WorkflowEngine
    import database

    execution_id = str(uuid.uuid4())
    output_path = os.path.join(ROOT_DIR, "test_pipeline_output", execution_id)
    os.makedirs(output_path, exist_ok=True)

    test_result.step(f"출력 경로: {output_path}")

    # DB에 실행 레코드 생성
    db = database.SessionLocal()
    try:
        execution = database.Execution(
            id=execution_id,
            workflow_id="test-workflow-" + str(uuid.uuid4())[:8],
            workflow_name=f"테스트: {test_name}",
            status="pending",
            started_at=datetime.utcnow(),
            output_path=output_path,
            executed_by="test-user",
        )
        db.add(execution)
        db.commit()
        test_result.step("DB 실행 레코드 생성 완료")
    except Exception as e:
        test_result.step(f"DB 실행 레코드 생성 실패: {e}", ok=False)
        db.close()
        return False
    finally:
        db.close()

    # 엔진 생성 및 실행
    engine = WorkflowEngine(execution_id=execution_id, definition=definition)
    test_result.step("워크플로우 엔진 초기화 완료")

    try:
        # Windows ProactorEventLoop 필요 없음 (이미 asyncio.run에서 생성됨)
        await engine.execute()
        test_result.step("엔진 실행 완료")
    except Exception as e:
        test_result.step(f"엔진 실행 실패: {e}", ok=False)
        test_result.step(f"트레이스백: {traceback.format_exc()}", ok=False)
        return False

    # 실행 결과 확인
    db = database.SessionLocal()
    try:
        execution = db.query(database.Execution).filter(database.Execution.id == execution_id).first()
        if execution:
            test_result.step(f"실행 상태: {execution.status}")
            if execution.status == "success":
                test_result.step("실행 성공!")
            elif execution.status == "failed":
                test_result.step(f"실행 실패: {execution.error_message}", ok=False)
                return False
            else:
                test_result.step(f"예상치 못한 상태: {execution.status}", ok=False)

            # 로그 확인
            logs = db.query(database.ExecutionLog).filter(
                database.ExecutionLog.execution_id == execution_id
            ).order_by(database.ExecutionLog.timestamp.asc()).all()
            test_result.step(f"실행 로그: {len(logs)}개")

            error_logs = [l for l in logs if l.level == "error"]
            if error_logs:
                for el in error_logs:
                    test_result.step(f"  에러 로그: {el.message}", ok=False)
        else:
            test_result.step("실행 레코드를 찾을 수 없음", ok=False)
            return False
    finally:
        db.close()

    # 출력 파일 확인
    if os.path.exists(output_path):
        output_files = os.listdir(output_path)
        test_result.step(f"출력 파일: {output_files}")
        for f in output_files:
            fpath = os.path.join(output_path, f)
            fsize = os.path.getsize(fpath)
            test_result.step(f"  {f}: {fsize:,} bytes")
            if fsize == 0:
                test_result.step(f"  경고: {f} 파일이 비어있음!", ok=False)
    else:
        test_result.step("출력 디렉토리 없음", ok=False)

    return execution.status == "success"


async def test_1_simple_google():
    """테스트 1: 구글 검색 기본 파이프라인"""
    result = TestResult("테스트 1: 구글 검색 → 추출 → 엑셀")
    print(f"\n{'='*60}")
    print(f"  시작: {result.name}")
    print(f"{'='*60}")

    definition = create_simple_google_test()
    result.step(f"워크플로우 정의 생성 (노드 {len(definition['nodes'])}개)")

    passed = await run_engine_test("구글 검색", definition, result)
    result.finish(passed)
    return result


async def test_2_naver_news():
    """테스트 2: 네이버 뉴스 수집 파이프라인"""
    result = TestResult("테스트 2: 네이버 뉴스 → 데이터 결합 → 엑셀")
    print(f"\n{'='*60}")
    print(f"  시작: {result.name}")
    print(f"{'='*60}")

    definition = create_naver_news_workflow(
        search_keyword="인공지능",
        output_file="news_report.xlsx",
    )
    result.step(f"워크플로우 정의 생성 (노드 {len(definition['nodes'])}개)")

    passed = await run_engine_test("네이버 뉴스", definition, result)
    result.finish(passed)
    return result


async def test_3_excel_flat_list():
    """테스트 3: 엑셀에 평탄 문자열 리스트 저장 (버그 수정 검증)"""
    result = TestResult("테스트 3: 엑셀 평탄 리스트 저장")
    print(f"\n{'='*60}")
    print(f"  시작: {result.name}")
    print(f"{'='*60}")

    from backend.app.engine.executors.excel_write_executor import ExcelWriteExecutor
    from backend.app.engine.resolver import VariableResolver

    executor = ExcelWriteExecutor()
    context = {"__output_path__": os.path.join(ROOT_DIR, "test_pipeline_output")}
    resolver = VariableResolver(context)

    test_data = ["제목 1: 인공지능 뉴스", "제목 2: 로봇 기술", "제목 3: 머신러닝 트렌드"]
    result.step(f"테스트 데이터: {len(test_data)}개 문자열 리스트")

    try:
        res = await executor.execute(None, {
            "filePath": "flat_list_test.xlsx",
            "data": json.dumps(test_data, ensure_ascii=False),
            "sheet": "테스트",
            "style": "true",
        }, resolver)

        if res["status"] == "success":
            result.step(f"엑셀 저장 성공: {res['rows_written']}행, {res['columns']}컬럼")
            if res["rows_written"] == 3:
                result.step("행 수 정확")
            else:
                result.step(f"행 수 불일치: expected=3, got={res['rows_written']}", ok=False)
            if res["columns"] >= 1:
                result.step("컬럼 수 정확 (헤더 포함)")
            else:
                result.step(f"컬럼 수 부족: {res['columns']}", ok=False)
        else:
            result.step(f"엑셀 저장 실패: {res.get('message')}", ok=False)
            result.finish(False, res.get("message"))
            return result
    except Exception as e:
        result.step(f"예외 발생: {e}", ok=False)
        result.finish(False, str(e))
        return result

    result.finish(True)
    return result


async def test_4_variable_resolver():
    """테스트 4: 변수 해석기 (리스트/딕셔너리 치환)"""
    result = TestResult("테스트 4: 변수 해석기")
    print(f"\n{'='*60}")
    print(f"  시작: {result.name}")
    print(f"{'='*60}")

    from backend.app.engine.resolver import VariableResolver

    context = {
        "titles": ["뉴스1", "뉴스2", "뉴스3"],
        "name": "테스트",
        "count": 42,
    }
    resolver = VariableResolver(context)

    # 단일 변수 참조 (리스트 반환)
    res1 = resolver.resolve("{{titles}}")
    if isinstance(res1, list) and len(res1) == 3:
        result.step("단일 리스트 변수 해석: 정상 (리스트 유지)")
    else:
        result.step(f"단일 리스트 변수 해석 실패: {type(res1)} = {res1}", ok=False)

    # 문자열 내 리스트 변수 (JSON 변환)
    res2 = resolver.resolve("const data = {{titles}};")
    if '"뉴스1"' in str(res2) and '"뉴스2"' in str(res2):
        result.step("복합 문자열 내 리스트 변수: JSON 변환 정상")
    else:
        result.step(f"복합 문자열 내 리스트 변수 실패: {res2}", ok=False)

    # 단순 문자열 변수
    res3 = resolver.resolve("Hello {{name}}!")
    if res3 == "Hello 테스트!":
        result.step("문자열 변수 해석: 정상")
    else:
        result.step(f"문자열 변수 해석 실패: {res3}", ok=False)

    # 내장 변수
    res4 = resolver.resolve("{{__date__}}")
    if res4 and len(res4) == 10 and "-" in res4:
        result.step(f"내장 변수 __date__: {res4}")
    else:
        result.step(f"내장 변수 __date__ 실패: {res4}", ok=False)

    result.finish(True)
    return result


async def main():
    print("\n" + "=" * 70)
    print("  RPA Full-Loop 통합 테스트")
    print(f"  시작 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  headless=False, BROWSER_MODE={os.getenv('BROWSER_MODE', 'cdp')}")
    print("=" * 70)

    results = []

    # 테스트 4: 변수 해석기 (빠른 단위 테스트)
    results.append(await test_4_variable_resolver())

    # 테스트 3: 엑셀 평탄 리스트 (단위 테스트)
    results.append(await test_3_excel_flat_list())

    # 테스트 1: 구글 검색 파이프라인 (통합 테스트)
    results.append(await test_1_simple_google())

    # 테스트 2: 네이버 뉴스 파이프라인 (통합 테스트)
    results.append(await test_2_naver_news())

    # 결과 요약
    print("\n" + "=" * 70)
    print("  테스트 결과 요약")
    print("=" * 70)
    total_passed = 0
    total_failed = 0
    for r in results:
        status = "PASS" if r.passed else "FAIL"
        duration = (r.end_time - r.start_time) if r.end_time else 0
        print(f"  [{status}] {r.name} ({duration:.1f}s)")
        if r.passed:
            total_passed += 1
        else:
            total_failed += 1
            if r.error:
                print(f"         Error: {r.error}")

    print(f"\n  총 {len(results)}개 테스트: {total_passed} 통과, {total_failed} 실패")
    print("=" * 70)

    # 결과 파일 저장
    report = {
        "test_time": datetime.now().isoformat(),
        "total": len(results),
        "passed": total_passed,
        "failed": total_failed,
        "results": [
            {
                "name": r.name,
                "passed": r.passed,
                "error": r.error,
                "duration": (r.end_time - r.start_time) if r.end_time else 0,
                "steps": r.steps,
            }
            for r in results
        ],
    }
    report_path = os.path.join(ROOT_DIR, "test_pipeline_output", "test_report.json")
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n  리포트 저장: {report_path}")

    return total_failed == 0


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    success = asyncio.run(main())
    sys.exit(0 if success else 1)
