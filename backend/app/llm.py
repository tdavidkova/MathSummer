"""Thin wrapper around the Azure OpenAI chat/vision API."""
import json
from typing import Any

from openai import AzureOpenAI

from .config import get_settings

_client: AzureOpenAI | None = None


def get_client() -> AzureOpenAI:
    global _client
    s = get_settings()
    if not s.is_configured:
        raise RuntimeError(
            "Azure OpenAI is not configured. Set AZURE_OPENAI_ENDPOINT and "
            "AZURE_OPENAI_API_KEY in backend/.env"
        )
    if _client is None:
        _client = AzureOpenAI(
            azure_endpoint=s.azure_openai_endpoint,
            api_key=s.azure_openai_api_key,
            api_version=s.azure_openai_api_version,
        )
    return _client


def chat_json(
    messages: list[dict[str, Any]],
    *,
    temperature: float = 0.2,
    max_tokens: int = 4096,
) -> dict:
    """Call the chat model in JSON mode and return the parsed object."""
    s = get_settings()
    client = get_client()
    resp = client.chat.completions.create(
        model=s.azure_openai_deployment,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        response_format={"type": "json_object"},
    )
    content = resp.choices[0].message.content or "{}"
    return json.loads(content)


def text_content(text: str) -> dict:
    return {"type": "text", "text": text}


def image_content(data_url: str) -> dict:
    return {"type": "image_url", "image_url": {"url": data_url}}
