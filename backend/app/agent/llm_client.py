"""
LLM Client — Groq Cloud + Ollama 이중 지원

BaseLLMClient (ABC)
  ├── GroqClient     — groq SDK, llama-3.3-70b-versatile
  └── OllamaClient   — httpx, Ollama /api/chat
"""

import json
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

from .config import (
    LLM_MODE, GROQ_API_KEY, GROQ_MODEL,
    INTERNAL_LLM_URL, INTERNAL_LLM_MODEL,
)


class BaseLLMClient(ABC):
    @abstractmethod
    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
    ) -> Dict[str, Any]:
        """LLM 호출 → {"content": str, "model": str}"""
        ...


class GroqClient(BaseLLMClient):
    def __init__(self):
        from groq import AsyncGroq
        self.client = AsyncGroq(api_key=GROQ_API_KEY)
        self.model = GROQ_MODEL

    async def chat(self, messages, temperature=0.1):
        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
        )
        return {
            "content": resp.choices[0].message.content,
            "model": self.model,
        }


class OllamaClient(BaseLLMClient):
    def __init__(self):
        import httpx
        self._httpx = httpx
        self.base_url = INTERNAL_LLM_URL.rstrip("/")
        self.model = INTERNAL_LLM_MODEL

    async def chat(self, messages, temperature=0.1):
        timeout = self._httpx.Timeout(connect=15.0, read=600.0, write=15.0, pool=15.0)
        async with self._httpx.AsyncClient(timeout=timeout) as client:
            print(f"[LLM] Ollama 호출 시작: model={self.model}, url={self.base_url}")
            resp = await client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                    "options": {"temperature": temperature},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            content = data.get("message", {}).get("content", "")
            print(f"[LLM] Ollama 응답 수신: {len(content)}자")
            return {
                "content": content,
                "model": self.model,
            }


def get_llm_client() -> BaseLLMClient:
    if LLM_MODE == "INTERNAL":
        return OllamaClient()
    return GroqClient()
