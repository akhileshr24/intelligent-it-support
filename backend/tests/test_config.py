"""Tests for Phase 1 configuration."""
import os
import pytest
from pathlib import Path

EXAMPLE_PATH = Path("F:/project/.env.example")

def test_env_example_exists():
    assert EXAMPLE_PATH.exists(), ".env.example must exist at repo root"

def test_env_example_has_tavily_key():
    content = EXAMPLE_PATH.read_text()
    assert "TAVILY_API_KEY=" in content, ".env.example must include TAVILY_API_KEY"

def test_env_example_has_model_keys():
    content = EXAMPLE_PATH.read_text()
    assert "GROQ_ROUTER_MODEL=openai/gpt-oss-20b" in content
    assert "GROQ_GRADER_MODEL=qwen/qwen3.8-27b" in content
    assert "GROQ_SMART_MODEL=openai/gpt-oss-120b" in content