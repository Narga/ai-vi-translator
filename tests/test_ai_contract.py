"""Contract dùng chung 2 provider client (26 v2 bước 3): viết TRƯỚC refactor D1.
Không gọi mạng thật (patch httpx.AsyncClient.post). Sau D1 file này phải xanh
nguyên văn — là lưới an toàn cho BaseAIClient."""

import asyncio

import httpx
import pytest
from unittest.mock import AsyncMock, patch

from core.ai_client import GeminiClient
from core.errors import TranslateCancelled
from core.key_rotator import KeyRotator
from core.openai_client import OpenAICompatClient


def _gemini_ok(text="Bản dịch Việt"):
    return httpx.Response(
        status_code=200,
        json={"candidates": [{"content": {"parts": [{"text": text}]}}]},
        request=httpx.Request("POST", "http://test"),
    )


def _openai_ok(text="Bản dịch Việt"):
    return httpx.Response(
        status_code=200,
        json={"choices": [{"message": {"content": text}}]},
        request=httpx.Request("POST", "http://test"),
    )


def _status(code):
    return httpx.Response(status_code=code, text="err",
                          request=httpx.Request("POST", "http://test"))


def run(coro):
    return asyncio.run(coro)


def _clients(keys):
    return [
        ("gemini", GeminiClient(KeyRotator(list(keys)), timeout_seconds=5)),
        ("openai", OpenAICompatClient(KeyRotator(list(keys)), model="m", base_url="http://x")),
    ]


def _ok(name):
    return _gemini_ok() if name == "gemini" else _openai_ok()


@pytest.mark.parametrize("name,client", _clients(["K1", "K2"]))
def test_all_keys_429_then_stop(name, client):
    async def go():
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as m:
            m.side_effect = [_status(429), _status(429)]
            with pytest.raises(RuntimeError, match="429"):
                await client.translate_chunk("Hi")
            return m.call_count

    assert run(go()) == 2  # mỗi key đúng 1 lần, hết key dừng


@pytest.mark.parametrize("name,client", _clients(["K1", "K2"]))
def test_429_interleaved_5xx_then_ok(name, client):
    async def go():
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as m:
            m.side_effect = [_status(429), _status(500), _ok(name)]
            out = await client.translate_chunk("Hi")
            return out, m.call_count

    out, calls = run(go())
    assert calls == 3 and out.strip()  # 429 đổi key, 5xx retry cùng key


@pytest.mark.parametrize("name,client", _clients(["K1"]))
def test_timeout_budget_exact(name, client):
    async def go():
        with patch("httpx.AsyncClient.post",
                   side_effect=httpx.TimeoutException("chậm")) as m:
            with pytest.raises(TimeoutError):
                await client.translate_chunk("Hi")
            return m.call_count

    assert run(go()) == 2  # đúng 2 attempt/chunk (MAX_SAME_KEY_ATTEMPTS)


@pytest.mark.parametrize("name,client", _clients(["K1"]))
def test_cancel_mid_request(name, client):
    import threading
    import time

    async def slow_post(*a, **k):
        await asyncio.sleep(5)
        return _ok(name)

    async def go():
        ev = threading.Event()

        async def trigger():
            await asyncio.sleep(0.1)
            ev.set()

        asyncio.ensure_future(trigger())
        t0 = time.monotonic()
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as m:
            m.side_effect = slow_post
            with pytest.raises(TranslateCancelled):
                await client.translate_chunk("Hi", abort=ev)
        return time.monotonic() - t0

    assert run(go()) < 2.0


@pytest.mark.parametrize("name,client", _clients(["K1"]))
def test_empty_response_stops(name, client):
    async def go():
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as m:
            m.return_value = _gemini_ok("   ") if name == "gemini" else _openai_ok("   ")
            with pytest.raises(ValueError, match="rỗng"):
                await client.translate_chunk("Hi")
            return m.call_count

    assert run(go()) == 1


@pytest.mark.parametrize("name,client", _clients(["K1"]))
def test_bad_schema_stops(name, client):
    async def go():
        bad = httpx.Response(status_code=200, json=[1, 2],
                             request=httpx.Request("POST", "http://test"))
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as m:
            m.return_value = bad
            with pytest.raises(ValueError, match="không hợp lệ"):
                await client.translate_chunk("Hi")
            return m.call_count

    assert run(go()) == 1


def test_gemini_safety_block_is_value_error():
    async def go():
        client = GeminiClient(KeyRotator(["K1"]), timeout_seconds=5)
        blocked = httpx.Response(status_code=200, json={"candidates": []},
                                 request=httpx.Request("POST", "http://test"))
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as m:
            m.return_value = blocked
            with pytest.raises(ValueError, match="an toàn"):
                await client.translate_chunk("Hi")
            return m.call_count

    assert run(go()) == 1  # sau D1 lỗi này mang code safety_block (vẫn là ValueError)
