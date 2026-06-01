from typing import Any

import httpx

from app.config import settings

AI_UNAVAILABLE = "AI service temporarily unavailable."
ANALYZE_UNAVAILABLE = {
    "summary": "AI unavailable. Manual review required.",
    "top_risks": [],
    "attack_chains": [],
    "priority_fixes": [],
}


def _headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if settings.ai_api_key:
        headers["Authorization"] = f"Bearer {settings.ai_api_key}"
    return headers


async def complete(
    messages: list[dict[str, str]],
    timeout: float | None = None,
    strategy: str | None = None,
    vector: str | None = None,
) -> str:
    payload: dict[str, Any] = {
        "model": settings.ai_model,
        "messages": messages,
        "temperature": 0.2,
    }
    # Pass extra metadata if the provider supports it (e.g. custom Anthropic fields)
    if strategy:
        payload['strategy'] = strategy
    if vector:
        payload['vector'] = vector

    try:
        async with httpx.AsyncClient(timeout=timeout or float(settings.ai_chat_timeout)) as client:
            response = await client.post(
                f"{settings.ai_base_url.rstrip('/')}/chat/completions",
                json=payload,
                headers=_headers(),
            )
            response.raise_for_status()
            data = response.json()
    except Exception:
        return AI_UNAVAILABLE

    choices = data.get("choices") or []
    if not choices:
        return AI_UNAVAILABLE

    message = choices[0].get("message") or {}
    content = str(message.get("content") or "").strip()
    return content or AI_UNAVAILABLE


async def is_available() -> bool:
    try:
        async with httpx.AsyncClient(timeout=float(settings.ai_check_timeout)) as client:
            response = await client.get(f"{settings.ai_base_url.rstrip('/')}/models", headers=_headers())
            response.raise_for_status()
            return True
    except Exception:
        return False
