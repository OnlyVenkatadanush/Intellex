from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class AgentState(BaseModel):
    session_id: str
    user_id: Optional[str] = None
    query: str
    plan: List[Dict[str, Any]] = []
    evidence: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    debates: List[Dict[str, Any]] = []
    consensus: Optional[str] = None
    confidence_score: float = 0.0
    report_markdown: Optional[str] = None
    citations: List[Dict[str, Any]] = []
    logs: List[Dict[str, Any]] = []


class Agent:
    def __init__(self, name: str, role: str, system_prompt: str):
        self.name = name
        self.role = role
        self.system_prompt = system_prompt

    async def call_llm(self, prompt: str, schema_format: Optional[str] = None) -> str:
        from backend.app.infrastructure.llm.manager import LLMManager
        provider = LLMManager.get_provider()
        return await provider.generate_text(prompt=prompt, system_prompt=self.system_prompt)
