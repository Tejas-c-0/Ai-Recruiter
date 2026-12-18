"""Stateless structured provider gateway."""

import json
import os
from pathlib import Path

import httpx
from pydantic import BaseModel, Field

provider = os.getenv("PROVIDER", "offline")


class Mark(BaseModel):
    score: int = Field(ge=0, le=100)
    reason: str = Field(min_length=1, max_length=500)


class ProviderError(RuntimeError):
    """An unavailable or invalid model response must never become a score."""


def identity():
    return {
        "provider": provider,
        "model": os.getenv("MODEL", "") if provider != "offline" else "practice",
        "prompt": "v2",
    }


def ask(schema, role, instruction, data):
    try:
        return _request(schema, role, instruction, data)
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError):
        raise ProviderError(
            "Model unavailable or returned invalid evidence. No grade recorded."
        ) from None


def _request(schema, role, instruction, data):
    folder = Path("prompts")
    variant = folder / f"{role}.txt"
    system = (
        (folder / "v2.txt").read_text()
        + (variant.read_text() if variant.exists() else "")
        + "\n"
        + instruction
        + "\n"
        + json.dumps(schema.model_json_schema())
    )
    key = os.getenv("MODEL_KEY", "")
    model = os.environ["MODEL"]
    msg = [dict(role="user", content=json.dumps(data))]
    if provider == "ollama":
        url = os.getenv("MODEL_URL", "").rstrip("/") or "http://127.0.0.1:11434"
        r = httpx.post(
            url + "/api/chat",
            json=dict(
                model=model,
                stream=False,
                format=schema.model_json_schema(),
                messages=[dict(role="system", content=system), *msg],
                options=dict(temperature=0.15, num_ctx=4096, num_predict=600),
                keep_alive="3m",
            ),
            timeout=150,
            trust_env=False,
        )
        raw = r.raise_for_status().json()["message"]["content"]
    elif provider == "anthropic":
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            json=dict(model=model, system=system, max_tokens=2000, messages=msg),
            timeout=60,
        )
        raw = r.raise_for_status().json()["content"][0]["text"]
    elif provider in ("openai", "local"):
        base = os.getenv("MODEL_URL", "") or (
            "https://api.openai.com/v1"
            if provider == "openai"
            else "http://127.0.0.1:11434/v1"
        )
        url = base.rstrip("/") + "/chat/completions"
        r = httpx.post(
            url,
            headers={"Authorization": "Bearer " + key},
            json=dict(
                model=model,
                response_format={"type": "json_object"},
                messages=[dict(role="system", content=system), *msg],
            ),
            timeout=60,
        )
        raw = r.raise_for_status().json()["choices"][0]["message"]["content"]
    else:
        raise ValueError("Invalid provider")
    return schema.model_validate_json(raw)
