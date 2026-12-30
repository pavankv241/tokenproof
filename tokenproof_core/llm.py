"""Minimal client for OpenAI-compatible chat APIs.

Base URLs are a fixed allow-list so the server cannot be pointed at other hosts.
"""
import httpx

PROVIDERS = {
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
}


class LLMError(Exception):
    """retryable: another provider may succeed (rate limit, outage, network)."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


async def chat(provider: str, api_key: str, model: str, system: str, user: str,
               transport: httpx.AsyncBaseTransport | None = None) -> dict:
    """Return {"text", "input_tokens", "output_tokens"}."""
    body = {
        "model": model,
        "temperature": 0,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    try:
        async with httpx.AsyncClient(timeout=90, transport=transport) as client:
            response = await client.post(
                f"{PROVIDERS[provider]}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=body,
            )
    except httpx.HTTPError as exc:
        raise LLMError(f"Could not reach {provider}: {type(exc).__name__}", retryable=True) from None
    if response.status_code != 200:
        raise LLMError(
            f"{provider} returned {response.status_code}: {response.text[:300]}",
            retryable=response.status_code == 429 or response.status_code >= 500,
        )
    try:
        data = response.json()
        choice = data["choices"][0]
        if choice.get("finish_reason") == "length":
            raise LLMError("The reply was cut off by the model's length limit")
        usage = data["usage"]
        return {
            "text": choice["message"]["content"] or "",
            "input_tokens": usage["prompt_tokens"],
            "output_tokens": usage["completion_tokens"],
        }
    except (KeyError, IndexError, TypeError, ValueError):
        raise LLMError(f"Unexpected response from {provider}") from None
