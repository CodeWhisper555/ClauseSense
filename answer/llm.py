"""Single LLM gateway for ClauseSense India.

This module is the ONLY place where LLM provider SDKs/clients are imported.
"""

from __future__ import annotations

import time
from typing import Callable

import httpx

from config import (
    LLM_FALLBACK_CHAIN,
    LLM_RATE_LIMIT_COOLDOWN_SECONDS,
    MAX_OUTPUT_TOKENS,
    PROVIDER_ENDPOINTS,
    TEMPERATURE,
    TIMEOUT_SECONDS,
    get_api_keys,
)
from schemas import LLMResponse


class ServiceUnavailable(RuntimeError):
    """Raised when all configured LLM providers fail or have no key."""


class BadRequestError(RuntimeError):
    """Raised on HTTP 400 — must surface error with NO fallback."""


class RateLimitError(RuntimeError):
    """Raised on HTTP 429 — triggers 60-second cooldown for that model."""


class ProviderAuthError(RuntimeError):
    """Raised on HTTP 401/403 — rotates immediately to the next key or model."""


class TransientProviderError(RuntimeError):
    """Raised on timeout, 404, or HTTP 5xx — retries once then falls back."""


_RATE_LIMITED_UNTIL: dict[str, float] = {}

ProviderCaller = Callable[[str, str, str, str, str], str]


def reset_rate_limits() -> None:
    """Clear per-model 429 cooldown timers (useful for tests)."""
    _RATE_LIMITED_UNTIL.clear()


def is_model_rate_limited(model_id: str, now: float | None = None) -> bool:
    """Return True if model_id is currently inside its 60-second 429 cooldown."""
    until = _RATE_LIMITED_UNTIL.get(model_id)
    if until is None:
        return False
    current = time.monotonic() if now is None else now
    if current >= until:
        _RATE_LIMITED_UNTIL.pop(model_id, None)
        return False
    return True


def _mark_rate_limited(model_id: str, now: float | None = None) -> None:
    current = time.monotonic() if now is None else now
    _RATE_LIMITED_UNTIL[model_id] = current + float(LLM_RATE_LIMIT_COOLDOWN_SECONDS)


def _call_gemini(
    model_id: str,
    api_key: str,
    system_prompt: str,
    user_prompt: str,
) -> str:
    url = PROVIDER_ENDPOINTS["gemini_generate"].format(model=model_id)
    if model_id.startswith("gemma"):
        payload: dict[str, object] = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}],
                }
            ],
            "generationConfig": {
                "temperature": TEMPERATURE,
                "maxOutputTokens": MAX_OUTPUT_TOKENS,
            },
        }
    else:
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": TEMPERATURE,
                "maxOutputTokens": MAX_OUTPUT_TOKENS,
                "responseMimeType": "application/json",
            },
        }

    try:
        with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
            resp = client.post(url, params={"key": api_key}, json=payload)
    except httpx.TimeoutException as exc:
        raise TransientProviderError(f"Gemini timeout on {model_id}: {exc}") from exc
    except httpx.HTTPError as exc:
        raise TransientProviderError(f"Gemini transport error on {model_id}: {exc}") from exc

    status = resp.status_code
    if status == 400:
        raise BadRequestError(f"Bad request (400) on {model_id}: {resp.text[:300]}")
    if status in (401, 403):
        raise ProviderAuthError(f"Auth/billing error ({status}) on {model_id}")
    if status == 429:
        raise RateLimitError(f"Rate limited (429) on {model_id}")
    if status >= 500 or status == 404:
        raise TransientProviderError(f"Server/model error ({status}) on {model_id}")
    if status >= 400:
        raise TransientProviderError(f"HTTP error ({status}) on {model_id}")

    data = resp.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise TransientProviderError(f"Empty candidates from {model_id}")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "".join(
        str(p.get("text", ""))
        for p in parts
        if not p.get("thought")
    ).strip()
    if not text:
        raise TransientProviderError(f"Empty text from {model_id}")
    return text


def _call_groq(
    model_id: str,
    api_key: str,
    system_prompt: str,
    user_prompt: str,
) -> str:
    from groq import APIStatusError, APITimeoutError, Groq

    client = Groq(api_key=api_key, timeout=float(TIMEOUT_SECONDS))
    try:
        completion = client.chat.completions.create(
            model=model_id,
            temperature=TEMPERATURE,
            max_tokens=MAX_OUTPUT_TOKENS,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
    except APITimeoutError as exc:
        raise TransientProviderError(f"Groq timeout on {model_id}: {exc}") from exc
    except APIStatusError as exc:
        code = getattr(exc, "status_code", 500)
        if code == 400:
            raise BadRequestError(f"Bad request (400) on {model_id}: {exc}") from exc
        if code in (401, 403):
            raise ProviderAuthError(f"Groq auth error ({code}) on {model_id}") from exc
        if code == 429:
            raise RateLimitError(f"Rate limited (429) on {model_id}") from exc
        if code >= 500 or code == 404:
            raise TransientProviderError(f"Groq server error ({code}) on {model_id}") from exc
        raise TransientProviderError(f"Groq HTTP error ({code}) on {model_id}") from exc
    except Exception as exc:  # noqa: BLE001
        raise TransientProviderError(f"Groq transport error on {model_id}: {exc}") from exc

    choices = getattr(completion, "choices", None) or []
    if not choices:
        raise TransientProviderError(f"Empty choices from {model_id}")
    text = str(getattr(choices[0].message, "content", "") or "").strip()
    if not text:
        raise TransientProviderError(f"Empty content from {model_id}")
    return text


def _default_provider_caller(
    provider: str,
    model_id: str,
    api_key: str,
    system_prompt: str,
    user_prompt: str,
) -> str:
    if provider == "gemini":
        return _call_gemini(model_id, api_key, system_prompt, user_prompt)
    if provider == "groq":
        return _call_groq(model_id, api_key, system_prompt, user_prompt)
    raise TransientProviderError(f"Unknown provider: {provider}")


def call_llm(
    system_prompt: str,
    user_prompt: str,
    provider_caller: ProviderCaller | None = None,
    preferred_model: str | None = None,
) -> LLMResponse:
    """Call configured LLM providers in strict fallback order with multi-key rotation.

    Order:
      1. gemini-3.5-flash-lite
      2. gemini-3.8-flash
      3. gemma-4-26b-a4b-it
      4. Groq openai/gpt-oss-120b
    """
    caller = provider_caller or _default_provider_caller
    last_error = "service unavailable"

    chain = list(LLM_FALLBACK_CHAIN)
    if preferred_model and preferred_model != "Auto":
        preferred = [pair for pair in chain if pair[1] == preferred_model]
        rest = [pair for pair in chain if pair[1] != preferred_model]
        chain = preferred + rest

    for provider, model_id in chain:
        keys = get_api_keys(provider)
        if not keys:
            continue
        if is_model_rate_limited(model_id):
            continue

        model_rate_limited = False
        for api_key in keys:
            for attempt in range(2):
                t0 = time.monotonic()
                try:
                    text = caller(provider, model_id, api_key, system_prompt, user_prompt)
                    latency_ms = round((time.monotonic() - t0) * 1000.0, 2)
                    return LLMResponse(
                        text=text,
                        model=model_id,
                        provider=provider,
                        latency_ms=latency_ms,
                    )
                except BadRequestError:
                    raise
                except ProviderAuthError as exc:
                    last_error = str(exc)
                    break  # Rotate to next key for this provider immediately
                except RateLimitError as exc:
                    last_error = str(exc)
                    # Try next key if available; mark model cooled down only if all keys hit 429
                    model_rate_limited = True
                    break
                except (TransientProviderError, httpx.TimeoutException) as exc:
                    last_error = str(exc)
                    model_rate_limited = False
                    if attempt == 0:
                        continue
                    break
                except httpx.HTTPStatusError as exc:
                    code = exc.response.status_code
                    if code == 400:
                        raise BadRequestError(f"Bad request (400) on {model_id}") from exc
                    if code in (401, 403):
                        last_error = f"Auth {code} on {model_id}"
                        break
                    if code == 429:
                        last_error = f"429 on {model_id}"
                        model_rate_limited = True
                        break
                    last_error = f"HTTP {code} on {model_id}"
                    model_rate_limited = False
                    if code >= 500 and attempt == 0:
                        continue
                    break
        if model_rate_limited:
            _mark_rate_limited(model_id)

    raise ServiceUnavailable(f"service unavailable: {last_error}")
