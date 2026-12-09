"""Settings, read once from the environment. A missing required value fails at start-up, not mid-chat."""

import dataclasses
import os
import pathlib

import dotenv

dotenv.load_dotenv()


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name) or default)


@dataclasses.dataclass(frozen=True, slots=True)
class Settings:
    business_name: str = os.environ.get("BUSINESS_NAME") or "Acme Store"
    # Any OpenAI-compatible chat-completions API: OpenAI, OpenRouter, Ollama, vLLM, LiteLLM...
    llm_base_url: str = (
        os.environ.get("LLM_BASE_URL") or "https://api.openai.com/v1"
    ).rstrip("/")
    llm_api_key: str = os.environ.get("LLM_API_KEY", "")
    llm_model: str = os.environ.get("LLM_MODEL") or "gpt-4o-mini"
    # Who gets the "a customer needs a human" message (WhatsApp number or BSUID). Empty = no escalation.
    staff_id: str = os.environ.get("STAFF_ID", "")
    db_path: pathlib.Path = pathlib.Path(
        os.environ.get("DB_PATH") or "data/assistant.db"
    )
    knowledge_file: pathlib.Path = pathlib.Path(
        os.environ.get("KNOWLEDGE_FILE") or "knowledge.md"
    )
    history_turns: int = _int("HISTORY_TURNS", 12)  # past messages sent to the model
    rate_limit_per_minute: int = _int("RATE_LIMIT_PER_MINUTE", 8)
    demo_mode: bool = os.environ.get("DEMO_MODE", "") == "1"  # enables /demo


settings = Settings()
