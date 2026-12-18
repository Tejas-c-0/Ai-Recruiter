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


def ask(schema, role, instruction, data):
    folder = Path("prompts")
    variant = folder / f"{role}.txt"
    system = (
        (folder / "v1.txt").read_text()
        + (variant.read_text() if variant.exists() else "")
        + instruction
        + json.dumps(schema.model_json_schema())
    )
    key = os.getenv("MODEL_KEY", "")
    model = os.environ["MODEL"]
    msg = [dict(role="user", content=json.dumps(data))]
    if provider == "anthropic":
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            json=dict(model=model, system=system, max_tokens=2000, messages=msg),
            timeout=60,
        )
        raw = r.raise_for_status().json()["content"][0]["text"]
    elif provider in ("openai", "local"):
        url = os.getenv("MODEL_URL", "https://api.openai.com/v1") + "/chat/completions"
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
