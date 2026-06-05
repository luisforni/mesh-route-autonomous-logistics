from abc import ABC, abstractmethod
from typing import Any

import structlog
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from meshroute.core.config import get_settings
from meshroute.core.redis_client import RedisStateStore

logger = structlog.get_logger(__name__)


def build_llm() -> BaseChatModel:
    settings = get_settings()
    if settings.use_local_llm:
        return ChatOpenAI(
            base_url=settings.local_llm_base_url,
            api_key="ollama",
            model=settings.local_llm_model,
            temperature=0,
        )
    return ChatOpenAI(
        api_key=settings.openai_api_key,
        model=settings.openai_model,
        temperature=0,
    )


class BaseAgent(ABC):
    """Abstract base for all MeshRoute agents."""

    def __init__(self, agent_id: str, store: RedisStateStore) -> None:
        self.id = agent_id
        self.store = store
        self.llm = build_llm()
        self.log = logger.bind(agent_id=agent_id, agent_type=self.__class__.__name__)

    @abstractmethod
    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        """Execute one decision cycle and return updated state."""
        ...

    async def save_state(self, state: dict[str, Any]) -> None:
        await self.store.set(self.id, state)

    async def load_state(self) -> dict[str, Any] | None:
        return await self.store.get(self.id)
