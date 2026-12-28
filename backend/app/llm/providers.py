"""Configurable LLM adapters (Gemini REST, OpenAI-compatible, Ollama) with timeouts, retries, and JSON validation.

Uses httpx directly to avoid pulling heavyweight vendor SDK dependencies.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import LexTraceError
from app.llm.base import LlmUsage, StructuredLegalAnswer


def _is_usable_key(key: str) -> bool:
    cleaned = key.strip()
    if not cleaned:
        return False
    upper = cleaned.upper()
    if upper.startswith(("PASTE_", "YOUR_", "CHANGE_", "<")):
        return False
    return True


def _extract_json_object(raw: str) -> dict[str, Any]:
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", text, flags=re.S)
    if not m:
        raise LexTraceError("LLM returned non-JSON response.", status_code=502, code="llm_invalid_json")
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError as exc:
        raise LexTraceError(
            f"LLM returned malformed JSON ({exc.msg}).",
            status_code=502,
            code="llm_invalid_json",
        ) from exc
    if not isinstance(obj, dict):
        raise LexTraceError("LLM JSON root must be an object.", status_code=502, code="llm_invalid_json")
    return obj


def _parse_structured_answer(raw_text: str) -> StructuredLegalAnswer:
    data = _extract_json_object(raw_text)
    try:
        return StructuredLegalAnswer.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0] if exc.errors() else {"loc": ("unknown",), "msg": "invalid schema"}
        loc = ".".join(str(p) for p in first.get("loc", ()))
        raise LexTraceError(
            f"LLM structured output failed validation at '{loc}': {first.get('msg')}.",
            status_code=502,
            code="llm_invalid_schema",
        ) from exc


def _post_with_retries(
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    timeout_s: int,
    max_retries: int,
) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            with httpx.Client(timeout=float(timeout_s)) as client:
                resp = client.post(url, headers=headers, json=payload)
            if resp.status_code in {429, 502, 503, 504} and attempt < max_retries:
                time.sleep(0.8 * (2**attempt))
                continue
            if resp.status_code == 401:
                raise LexTraceError(
                    "Model API rejected authentication (HTTP 401). Check your API key.",
                    status_code=502,
                    code="llm_auth_error",
                )
            if resp.status_code == 402:
                raise LexTraceError(
                    "Model API reported insufficient balance/quota (HTTP 402).",
                    status_code=502,
                    code="llm_quota_error",
                )
            if resp.status_code >= 400:
                raise LexTraceError(
                    f"Model endpoint returned HTTP {resp.status_code}.",
                    status_code=502,
                    code="llm_http_error",
                )
            return resp.json()
        except httpx.TimeoutException as exc:
            last_err = exc
            if attempt < max_retries:
                time.sleep(0.5 * (2**attempt))
                continue
            raise LexTraceError(
                f"Model endpoint timed out after {timeout_s}s.",
                status_code=504,
                code="llm_timeout",
            ) from exc
        except LexTraceError:
            raise
        except Exception as exc:
            last_err = exc
            if attempt < max_retries:
                time.sleep(0.5 * (2**attempt))
                continue
    raise LexTraceError(f"Model request failed: {last_err}", status_code=502, code="llm_error")


class GeminiProvider:
    name = "gemini"
    is_external = True

    def __init__(self, api_key: str, model: str, timeout_s: int = 30, max_retries: int = 2) -> None:
        self.api_key = api_key
        self.model_name = model
        self.timeout_s = timeout_s
        self.max_retries = max_retries

    def is_available(self) -> tuple[bool, str]:
        if not _is_usable_key(self.api_key):
            return False, "GEMINI_API_KEY is not configured."
        return True, f"Configured ({self.model_name}, external Gemini API)"

    def generate_structured(
        self, system_prompt: str, user_prompt: str
    ) -> tuple[StructuredLegalAnswer, LlmUsage]:
        if not _is_usable_key(self.api_key):
            raise LexTraceError("GEMINI_API_KEY is missing.", status_code=503, code="llm_unconfigured")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent"
        )
        headers = {"Content-Type": "application/json", "x-goog-api-key": self.api_key}
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        }
        data = _post_with_retries(url, headers, payload, self.timeout_s, self.max_retries)
        candidates = data.get("candidates") or []
        if not candidates:
            raise LexTraceError("Gemini returned no candidates.", status_code=502, code="llm_empty")
        raw_text = "".join(
            part.get("text", "") for part in candidates[0].get("content", {}).get("parts", [])
        )
        parsed = _parse_structured_answer(raw_text)
        meta = data.get("usageMetadata") or {}
        usage = LlmUsage(
            provider=self.name,
            model_name=self.model_name,
            external_used=True,
            tokens_in=int(meta.get("promptTokenCount", 0)),
            tokens_out=int(meta.get("candidatesTokenCount", 0)),
        )
        return parsed, usage


class OpenAICompatProvider:
    name = "openai_compat"
    is_external = True

    def __init__(
        self, base_url: str, api_key: str, model: str, timeout_s: int = 30, max_retries: int = 2
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model_name = model
        self.timeout_s = timeout_s
        self.max_retries = max_retries

    def is_available(self) -> tuple[bool, str]:
        if not (self.base_url and _is_usable_key(self.api_key) and self.model_name):
            return False, "OPENAI_COMPAT_BASE_URL, API_KEY, and MODEL must all be set."
        return True, f"Configured ({self.model_name}, external OpenAI-compatible)"

    def generate_structured(
        self, system_prompt: str, user_prompt: str
    ) -> tuple[StructuredLegalAnswer, LlmUsage]:
        if not (self.base_url and _is_usable_key(self.api_key) and self.model_name):
            raise LexTraceError("OpenAI-compatible endpoint incomplete.", status_code=503, code="llm_unconfigured")
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model_name,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        data = _post_with_retries(url, headers, payload, self.timeout_s, self.max_retries)
        choices = data.get("choices") or []
        if not choices:
            raise LexTraceError("Model returned no choices.", status_code=502, code="llm_empty")
        raw_text = choices[0].get("message", {}).get("content", "")
        parsed = _parse_structured_answer(raw_text)
        u = data.get("usage") or {}
        usage = LlmUsage(
            provider=self.name,
            model_name=self.model_name,
            external_used=True,
            tokens_in=int(u.get("prompt_tokens", 0)),
            tokens_out=int(u.get("completion_tokens", 0)),
        )
        return parsed, usage


class OllamaProvider:
    name = "ollama"
    is_external = False

    def __init__(self, base_url: str, model: str, timeout_s: int = 45, max_retries: int = 1) -> None:
        self.base_url = base_url.rstrip("/")
        self.model_name = model
        self.timeout_s = timeout_s
        self.max_retries = max_retries

    def is_available(self) -> tuple[bool, str]:
        try:
            with httpx.Client(timeout=2.5) as client:
                r = client.get(f"{self.base_url}/api/tags")
            if r.status_code == 200:
                return True, f"Ollama reachable ({self.model_name}, local)"
            return False, f"Ollama returned HTTP {r.status_code}"
        except Exception:
            return False, f"Ollama not reachable at {self.base_url}"

    def generate_structured(
        self, system_prompt: str, user_prompt: str
    ) -> tuple[StructuredLegalAnswer, LlmUsage]:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model_name,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.0},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        data = _post_with_retries(url, {"Content-Type": "application/json"}, payload, self.timeout_s, self.max_retries)
        raw_text = data.get("message", {}).get("content", "")
        parsed = _parse_structured_answer(raw_text)
        usage = LlmUsage(
            provider=self.name,
            model_name=self.model_name,
            external_used=False,
            tokens_in=int(data.get("prompt_eval_count", 0)),
            tokens_out=int(data.get("eval_count", 0)),
        )
        return parsed, usage


def build_llm_provider(settings: Settings) -> GeminiProvider | OpenAICompatProvider | OllamaProvider | None:
    if settings.llm_provider == "gemini" and _is_usable_key(settings.gemini_api_key):
        return GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            timeout_s=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
    if (
        settings.llm_provider == "openai_compat"
        and settings.openai_compat_base_url
        and _is_usable_key(settings.openai_compat_api_key)
        and settings.openai_compat_model
    ):
        return OpenAICompatProvider(
            base_url=settings.openai_compat_base_url,
            api_key=settings.openai_compat_api_key,
            model=settings.openai_compat_model,
            timeout_s=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
    if settings.llm_provider == "ollama":
        return OllamaProvider(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            timeout_s=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
    return None
