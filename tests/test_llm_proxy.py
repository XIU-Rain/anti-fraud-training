"""代理配置测试：客户端不能偷偷继承 Windows 系统代理。

背景：httpx 的 trust_env=True 会通过 urllib.request.getproxies() 读注册表里的
系统代理（如 Clash 127.0.0.1:7897）。代理一抖，所有请求都变成 502，页面只显示
「对方暂时没有回应」。这里固定住「默认直连、显式配置才走代理」的行为。
"""

from __future__ import annotations

import pytest

from core import llm


def _clear_proxy_env(monkeypatch):
    for name in ("LLM_PROXY", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)


def test_proxy_url_prefers_llm_proxy(monkeypatch):
    monkeypatch.setenv("LLM_PROXY", "http://127.0.0.1:7897")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:8888")
    assert llm._proxy_url() == "http://127.0.0.1:7897"


def test_proxy_url_falls_back_to_https_proxy(monkeypatch):
    monkeypatch.delenv("LLM_PROXY", raising=False)
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:8888")
    assert llm._proxy_url() == "http://127.0.0.1:8888"


def test_proxy_url_none_without_config(monkeypatch):
    _clear_proxy_env(monkeypatch)
    assert llm._proxy_url() is None


def test_default_client_connects_directly(monkeypatch):
    """没有显式代理时，请求本机关闭端口应当直接连接失败（而不是被代理返回 502）。"""
    _clear_proxy_env(monkeypatch)
    client = llm.build_http_client(timeout=2)
    with pytest.raises(Exception) as info:
        client.get("http://127.0.0.1:9/")
    assert info.type.__name__ in ("ConnectError", "ConnectTimeout")


def test_explicit_proxy_is_used(monkeypatch):
    """配置了 LLM_PROXY 后，请求会发给代理而不是目标站。"""
    monkeypatch.setenv("LLM_PROXY", "http://127.0.0.1:9")
    client = llm.build_http_client(timeout=2)
    with pytest.raises(Exception):
        client.get("http://example.com/")
