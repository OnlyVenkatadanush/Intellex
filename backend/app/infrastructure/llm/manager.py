from backend.app.config import settings
from backend.app.domain.llm_provider import LLMProvider
from backend.app.infrastructure.llm.gemini import GeminiProvider
from backend.app.infrastructure.llm.groq import GroqProvider
from backend.app.infrastructure.llm.ollama import OllamaProvider


class LLMManager:
    @staticmethod
    def get_provider(provider_name: str = None) -> LLMProvider:
        p_name = (provider_name or settings.LLM_PROVIDER).lower()
        if p_name == "groq" and settings.GROQ_API_KEY:
            return GroqProvider()
        if p_name == "gemini" and settings.GEMINI_API_KEY:
            return GeminiProvider()
        if p_name == "ollama":
            return OllamaProvider(host=settings.OLLAMA_HOST, model=settings.OLLAMA_MODEL)

        if settings.GROQ_API_KEY:
            return GroqProvider()
        if settings.GEMINI_API_KEY:
            return GeminiProvider()
        if p_name in ("groq", "gemini"):
            return OllamaProvider(host=settings.OLLAMA_HOST, model=settings.OLLAMA_MODEL)
        raise RuntimeError("No LLM provider configured. Set GROQ_API_KEY, GEMINI_API_KEY, or run Ollama.")
