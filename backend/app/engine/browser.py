"""
BrowserManager — Windows 호환 Playwright 브라우저 풀 (CDP 모드 지원)

[모드]
  1. default: Playwright 내장 Chromium 사용 (스텔스 설정 포함)
  2. cdp:     시스템에 설치된 실제 Chrome을 subprocess로 실행하고 CDP로 연결.
             → 쿠팡, 네이버쇼핑 등 Akamai/봇 탐지 사이트도 정상 접속 가능.

  환경변수 BROWSER_MODE=cdp 로 설정하면 CDP 모드 활성화 (기본값: cdp).

[해결 전략]
  engine.execute() 전체를 별도 스레드에서 새로운 ProactorEventLoop로 실행.
  → asyncio.run()이 ProactorEventLoop를 생성하므로 Playwright subprocess 호환.
  → uvicorn의 SelectorEventLoop와 완전히 격리.
  → 엔진 내부 코드(async/await)는 일절 수정 불필요.

[주의]
  각 스레드마다 독립된 이벤트 루프가 생성되므로,
  Playwright 인스턴스를 클래스 레벨로 캐시하지 않음.
  매 실행마다 새로운 playwright → browser → context → page 생성.
"""

import os
import sys
import asyncio
import shutil
import subprocess
import threading
from dotenv import load_dotenv
from playwright.async_api import async_playwright

load_dotenv()

# Chrome 실행파일 경로 후보 (Windows + Linux)
_CHROME_PATHS = [
    # Windows
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    # Linux
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/opt/google/chrome/chrome",
]

# 스텔스 모드용 초기화 스크립트 (default + CDP 모드 모두 적용)
STEALTH_INIT_SCRIPT = """
// navigator.webdriver 제거
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });

// 리얼리스틱 플러그인
Object.defineProperty(navigator, 'plugins', {
    get: () => {
        const p = [
            { name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer', description: 'Portable Document Format' },
            { name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai', description: '' },
            { name: 'Native Client', filename: 'internal-nacl-plugin', description: '' }
        ];
        p.length = 3;
        return p;
    }
});

// 언어 설정
Object.defineProperty(navigator, 'languages', { get: () => ['ko-KR', 'ko', 'en-US', 'en'] });

// chrome 객체 완성
window.chrome = {
    runtime: { onMessage: { addListener: () => {}, removeListener: () => {} }, sendMessage: () => {} },
    app: { isInstalled: false, InstallState: { INSTALLED: 'installed', NOT_INSTALLED: 'not_installed' }, getDetails: () => null },
    csi: () => ({})
};

// permissions API 패치 (Google 봇탐지 우회)
if (navigator.permissions) {
    const origQuery = navigator.permissions.query.bind(navigator.permissions);
    navigator.permissions.query = (params) => {
        if (params.name === 'notifications') {
            return Promise.resolve({ state: Notification.permission || 'prompt' });
        }
        return origQuery(params);
    };
}

// WebGL 벤더 정보 (fingerprint 회피)
try {
    const getParam = WebGLRenderingContext.prototype.getParameter;
    WebGLRenderingContext.prototype.getParameter = function(p) {
        if (p === 37445) return 'Intel Inc.';
        if (p === 37446) return 'Intel Iris OpenGL Engine';
        return getParam.call(this, p);
    };
} catch(e) {}

// connection.rtt (네트워크 fingerprint)
try {
    if (navigator.connection) {
        Object.defineProperty(navigator.connection, 'rtt', { get: () => 50 });
    }
} catch(e) {}
"""


def _find_chrome() -> str:
    """시스템에 설치된 Chrome 실행파일 경로를 찾는다."""
    for path in _CHROME_PATHS:
        if os.path.isfile(path):
            return path
    # PATH에서 찾기
    found = (
        shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
        or shutil.which("chrome")
        or shutil.which("chromium-browser")
        or shutil.which("chromium")
    )
    if found:
        return found
    return ""


class BrowserManager:
    _semaphore = threading.Semaphore(3)
    _cdp_port_counter = 9222  # CDP 포트 (동시 실행 시 증가)
    _port_lock = threading.Lock()

    @classmethod
    def get_semaphore(cls):
        return cls._semaphore

    @classmethod
    def _next_cdp_port(cls) -> int:
        with cls._port_lock:
            port = cls._cdp_port_counter
            cls._cdp_port_counter += 1
            if cls._cdp_port_counter > 9230:
                cls._cdp_port_counter = 9222
            return port

    @staticmethod
    async def create_context() -> tuple:
        """
        브라우저 모드에 따라 적절한 방식으로 생성.

        반환값: (playwright_instance, browser, context)
          - CDP 모드: playwright_instance 에 chrome subprocess도 포함된 tuple wrapper
        """
        mode = os.getenv("BROWSER_MODE", "cdp").lower()

        if mode == "cdp":
            return await BrowserManager._create_cdp_context()
        else:
            return await BrowserManager._create_default_context()

    @staticmethod
    async def _create_cdp_context() -> tuple:
        """실제 Chrome을 subprocess로 실행하고 CDP로 연결."""
        chrome_path = _find_chrome()
        if not chrome_path:
            print("[BrowserManager] Chrome을 찾을 수 없습니다. default 모드로 전환합니다.")
            return await BrowserManager._create_default_context()

        port = BrowserManager._next_cdp_port()
        user_data_dir = os.path.join(os.getcwd(), "chrome_cdp_profiles", f"profile_{port}")
        os.makedirs(user_data_dir, exist_ok=True)

        app_env = os.getenv("APP_ENV", "local")
        default_headless = "true" if app_env == "prod" else "false"
        headless = os.getenv("BROWSER_HEADLESS", default_headless).lower() in ("true", "1", "yes")

        chrome_args = [
            chrome_path,
            f"--remote-debugging-port={port}",
            f"--user-data-dir={user_data_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--disable-background-timer-throttling",
            "--disable-backgrounding-occluded-windows",
            "--window-size=1920,1080",
        ]
        if headless:
            chrome_args.append("--headless=new")

        chrome_args.append("about:blank")

        print(f"[BrowserManager] CDP 모드: Chrome 시작 (port={port})")
        chrome_proc = subprocess.Popen(
            chrome_args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # Chrome이 시작되기를 기다림
        await asyncio.sleep(2)

        pw = await async_playwright().start()

        # CDP 연결 재시도 (Chrome 시작이 느릴 수 있음)
        browser = None
        for attempt in range(5):
            try:
                browser = await pw.chromium.connect_over_cdp(f"http://localhost:{port}")
                break
            except Exception as e:
                if attempt < 4:
                    await asyncio.sleep(1)
                else:
                    print(f"[BrowserManager] CDP 연결 실패: {e}")
                    chrome_proc.terminate()
                    await pw.stop()
                    raise

        context = browser.contexts[0] if browser.contexts else await browser.new_context()

        # CDP 모드에서도 stealth script 주입 (Google 등 봇탐지 우회)
        await context.add_init_script(STEALTH_INIT_SCRIPT)

        # pw 객체에 chrome_proc 참조를 붙여서 cleanup에서 종료할 수 있게 함
        pw._chrome_proc = chrome_proc
        pw._is_cdp = True

        return pw, browser, context

    @staticmethod
    async def _create_default_context() -> tuple:
        """기존 Playwright Chromium 직접 실행 방식 (스텔스 설정 포함)."""
        app_env = os.getenv("APP_ENV", "local")
        default_headless = "true" if app_env == "prod" else "false"
        headless = os.getenv("BROWSER_HEADLESS", default_headless).lower() in ("true", "1", "yes")

        pw = await async_playwright().start()
        browser = await pw.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1920, "height": 1080},
            locale="ko-KR",
            timezone_id="Asia/Seoul",
        )
        await context.add_init_script(STEALTH_INIT_SCRIPT)

        pw._chrome_proc = None
        pw._is_cdp = False

        return pw, browser, context

    @staticmethod
    async def cleanup(pw, browser, context):
        """Playwright 리소스 정리 (CDP 모드일 경우 Chrome subprocess도 종료)."""
        try:
            if context:
                await context.close()
        except Exception:
            pass
        try:
            if browser:
                await browser.close()
        except Exception:
            pass
        try:
            if pw:
                await pw.stop()
        except Exception:
            pass
        # CDP 모드에서 Chrome subprocess 종료
        try:
            chrome_proc = getattr(pw, "_chrome_proc", None)
            if chrome_proc:
                chrome_proc.terminate()
                chrome_proc.wait(timeout=5)
        except Exception:
            pass


# ── 실행 중인 엔진 추적 (취소 지원) ──
_running_engines: dict[str, threading.Event] = {}  # execution_id → cancel_event
_engines_lock = threading.Lock()


def cancel_engine(execution_id: str) -> bool:
    """실행 중인 엔진의 취소 이벤트를 설정. 성공 시 True."""
    with _engines_lock:
        event = _running_engines.get(execution_id)
        if event:
            event.set()
            return True
    return False


def run_engine_in_thread(engine) -> None:
    """
    워크플로우 엔진을 별도 스레드에서 실행 (fire-and-forget).

    핵심: 새 스레드 안에서 asyncio.run()을 호출하면
    Windows에서 ProactorEventLoop가 자동 생성됨.
    → Playwright subprocess transport 정상 동작.
    """
    cancel_event = threading.Event()

    # 엔진에 cancel_event 주입
    engine._cancel_event = cancel_event

    def _worker():
        with _engines_lock:
            _running_engines[engine.execution_id] = cancel_event
        try:
            if sys.platform == "win32":
                asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
            asyncio.run(engine.execute())
        except Exception as e:
            print(f"[Engine Thread Error] {e}")
        finally:
            with _engines_lock:
                _running_engines.pop(engine.execution_id, None)

    thread = threading.Thread(target=_worker, daemon=True, name=f"engine-{engine.execution_id[:8]}")
    thread.start()
