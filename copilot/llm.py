"""Minimal client for a local Ollama model (no API key needed)."""
from __future__ import annotations

import os
import re

import requests

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("COPILOT_MODEL", "qwen3:1.7b")


def chat(messages: list[dict], model: str = MODEL, temperature: float = 0.0, timeout: int = 180) -> str:
    resp = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": model,
            "messages": messages,
            "stream": False,
            "think": False,  # qwen3: skip the reasoning trace, answer directly
            "options": {"temperature": temperature, "num_ctx": 4096},
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    text = resp.json()["message"]["content"]
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def extract_sql(text: str) -> str:
    """Pull the SQL out of a model reply (fenced block preferred)."""
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, flags=re.S | re.I)
    if m:
        return m.group(1).strip()
    m = re.search(r"\b(with|select)\b.*", text, flags=re.S | re.I)
    return m.group(0).strip() if m else text.strip()
