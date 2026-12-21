"""Google Gemini service using the official ``google-genai`` Python SDK."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from config import get_settings

logger = logging.getLogger(__name__)


class GeminiServiceError(RuntimeError):
    """Raised when Gemini configuration is missing or an API call fails."""


def normalize_model_name(name: str) -> str:
    cleaned = name.strip()
    return cleaned if cleaned.startswith("models/") else f"models/{cleaned}"


def _require_api_key() -> str:
    key = get_settings().gemini_api_key
    if not key or key.startswith("your_"):
        raise GeminiServiceError(
            "GEMINI_API_KEY is missing or still set to a placeholder in backend/.env."
        )
    return key


def get_genai_client() -> genai.Client:
    """Create a configured official Google Gen AI SDK client."""
    settings = get_settings()
    api_key = _require_api_key()
    return genai.Client(
        api_key=api_key,
        http_options=genai_types.HttpOptions(
            timeout=settings.gemini_timeout_seconds * 1000
        ),
    )


def _handle_api_error(exc: Exception, operation: str, model_name: str) -> GeminiServiceError:
    if isinstance(exc, genai_errors.APIError):
        status = getattr(exc, "code", None)
        if status == 429:
            return GeminiServiceError(
                f"Gemini rate limit exceeded during {operation} ({model_name}). Please retry shortly."
            )
        if status == 404:
            return GeminiServiceError(
                f"Gemini model '{model_name}' was not found or is unavailable for this API key."
            )
        return GeminiServiceError(
            f"Gemini API error during {operation} ({model_name}, HTTP {status}): {exc.message}"
        )
    if isinstance(exc, TimeoutError):
        return GeminiServiceError(
            f"Gemini request timed out during {operation} ({model_name})."
        )
    return GeminiServiceError(f"Gemini {operation} failed ({model_name}): {exc}")


def _extract_json(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
    return json.loads(text)


def generate_text(system_prompt: str, user_prompt: str) -> tuple[str, str]:
    """Generate a grounded text response using the configured Gemini model."""
    if not user_prompt or not user_prompt.strip():
        raise GeminiServiceError("Prompt must not be empty.")

    settings = get_settings()
    model_name = settings.gemini_model
    client = get_genai_client()

    try:
        response = client.models.generate_content(
            model=normalize_model_name(model_name),
            contents=user_prompt,
            config=genai_types.GenerateContentConfig(
                system_instruction=system_prompt.strip() or None,
            ),
        )
        text = (response.text or "").strip()
        if not text:
            raise GeminiServiceError("Gemini returned an empty response.")
        return text, model_name
    except GeminiServiceError:
        raise
    except Exception as exc:
        logger.warning("Gemini text generation failed (%s): %s", model_name, type(exc).__name__)
        raise _handle_api_error(exc, "generation", model_name) from exc


def generate_json(system_prompt: str, user_prompt: str) -> tuple[dict[str, Any], str]:
    """Generate a structured JSON response using Gemini JSON mime-type mode."""
    if not user_prompt or not user_prompt.strip():
        raise GeminiServiceError("Prompt must not be empty.")

    settings = get_settings()
    model_name = settings.gemini_model
    client = get_genai_client()

    try:
        response = client.models.generate_content(
            model=normalize_model_name(model_name),
            contents=user_prompt,
            config=genai_types.GenerateContentConfig(
                system_instruction=(
                    system_prompt.strip()
                    + "\nRespond with valid JSON only."
                ),
                response_mime_type="application/json",
            ),
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            raise GeminiServiceError("Gemini returned an empty JSON response.")
        return _extract_json(raw_text), model_name
    except json.JSONDecodeError as exc:
        raise GeminiServiceError(
            f"Gemini model '{model_name}' returned invalid JSON: {exc}"
        ) from exc
    except GeminiServiceError:
        raise
    except Exception as exc:
        logger.warning("Gemini JSON generation failed (%s): %s", model_name, type(exc).__name__)
        raise _handle_api_error(exc, "structured generation", model_name) from exc
