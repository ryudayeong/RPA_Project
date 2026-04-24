from abc import ABC, abstractmethod
from playwright.async_api import Page
from ..resolver import VariableResolver


class BaseExecutor(ABC):
    @abstractmethod
    async def execute(self, page: Page, params: dict, resolver: VariableResolver):
        """모든 실행기가 공통으로 구현해야 할 메서드"""
        pass
