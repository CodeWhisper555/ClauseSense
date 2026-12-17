"""Pytest configuration and shared fixtures for ClauseSense India."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


@pytest.fixture
def clear_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure all provider API keys (single, plural, and numbered) are unset in tests."""
    for base in ("GEMINI_API_KEY", "GROQ_API_KEY", "SARVAM_API_KEY"):
        monkeypatch.delenv(base, raising=False)
        monkeypatch.delenv(f"{base}S", raising=False)
        for idx in range(1, 10):
            monkeypatch.delenv(f"{base}_{idx}", raising=False)
