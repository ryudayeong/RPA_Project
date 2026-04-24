import asyncio
from app.engine.workflow_engine import WorkflowEngine
import sys
import os

# 현재 폴더(backend)를 파이썬 모듈 검색 경로에 추가합니다.
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import asyncio
from app.engine.workflow_engine import WorkflowEngine
# 명세서 부록의 스키마를 따르는 가짜 설계도
mock_definition = {
    "nodes": [
        {"id": "node-1", "type": "manual_trigger", "data": {"label": "시작", "params": {}}},
        {"id": "node-2", "type": "url_navigate", "data": {"label": "구글 이동", "params": {"url": "https://www.google.com"}}},
        {"id": "node-3", "type": "text_input", "data": {"label": "검색어 입력", "params": {"selector": "[name='q']", "value": "RPA Legacy Project"}}}
    ],
    "edges": [
        {"id": "edge-1", "source": "node-1", "target": "node-2"},
        {"id": "edge-2", "source": "node-2", "target": "node-3"}
    ]
}

async def test():
    engine = WorkflowEngine(execution_id="test_run_001", definition=mock_definition)
    await engine.execute()

if __name__ == "__main__":
    asyncio.run(test())
