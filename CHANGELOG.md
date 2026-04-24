# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [3.0.0] - 2026-02-26

### Added

**Hybrid Workflow Editor (AI + Manual)**
- AI Assistant panel in workflow editor (`AiAssistPanel.vue`)
- `POST /api/agent/generate-nodes` endpoint for AI node generation
- `WorkflowBuilder.build_nodes_only()` with sequential ID support
- AI-generated nodes merge seamlessly into manual editor canvas

**Headless Browser Monitoring**
- Per-node step screenshot capture during workflow execution
- `ENABLE_STEP_SCREENSHOTS` environment variable for on/off control
- `GET /api/agent/executions/{id}/screenshots/{filename}` API endpoint
- Real-time screenshot display in AgentView timeline
- Fullscreen screenshot overlay with click-to-zoom
- `screenshot_url` field in AgentEvent SSE stream

**News & Market Data Crawling**
- Verified selectors for `news.naver.com` (headlines, summary, press, links)
- Verified selectors for `finance.naver.com` (KOSPI, KOSDAQ, change rate)
- Expanded selectors for `search.naver.com` (news_title, news_summary)
- Expanded selectors for `google.com` (search_input, result_link, result_snippet)
- News crawling rules in PLAN_SYSTEM_PROMPT (mandatory save step)
- Market analysis + email workflow example (Example 4)

**Stealth & Anti-Detection**
- Complete rewrite of `STEALTH_INIT_SCRIPT` with advanced anti-detection
  - Realistic plugin objects (Chrome PDF Plugin, PDF Viewer, Native Client)
  - Complete `chrome` object (runtime, app, csi)
  - Permissions API patch for Google bot detection bypass
  - WebGL vendor spoofing (Intel Iris OpenGL Engine)
  - Network fingerprint spoofing (`connection.rtt`)
- CDP mode now also injects stealth script (previously default mode only)

**Self-Healing Improvements**
- Rule 7: `aria-label` based fallback from `[name="..."]` selectors
- Rule 8: `placeholder` based fallback alternatives
- Rule 9: `input[type]` based fallback with `role="textbox"` alternative

**Dashboard UI**
- Skeleton loading UI (replaces plain spinner)
- Gradient hover effects on stats cards
- Gradient icon backgrounds

**Code Quality**
- `asyncio.CancelledError` handling in SSE endpoints (clean disconnect)
- SSE JSON parse error logging in frontend
- `print()` to `logger` conversion in `workflow_generator.py`
- LLM call timing measurement in `agent_controller.py`
- Structured logging via `logging.getLogger()` in agent modules

### Changed

**Deployment & Configuration**
- Dockerfile: Playwright version parameterized with `ARG PLAYWRIGHT_VERSION`
- `config.py`: Hardcoded company IPs replaced with `os.getenv()` fallbacks
- `nginx.conf`: Added gzip compression and `/assets/` cache headers (1 year, immutable)
- `.env.example`: Updated with all environment variables including `ENABLE_STEP_SCREENSHOTS`

**Agent Controller**
- `_poll_execution_logs` now passes `screenshot_url` from log details to SSE events
- LLM chat calls include timing measurement (`logger.info`)

**Version**
- Bumped from 2.1.0 to 3.0.0

## [2.1.0] - 2026-02-25

### Added
- Presentation documentation
- QC test documentation

## [2.0.0] - 2026-02-24

### Added
- AI Agent workflow automation (natural language to workflow)
- 2-Phase execution protocol (generate + parameters_required STOP, then execute)
- 29+ executor types for browser automation
- 4-level Self-Healing selector system
- SSE real-time event streaming
- Vue Flow visual workflow editor
- File upload with drag-and-drop support
- HOME/COMPANY environment switching
- Docker multi-stage build with nginx
